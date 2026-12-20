from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterator
from uuid import UUID

from backend.database import DATABASE_FILENAME, initialize_database


# Backup and restore can hold both databases, archive copies and a rollback journal in /tmp.
MAX_DATABASE_BYTES = 64 * 1024 * 1024

SELECT_SNAPSHOT = "SELECT database_bytes FROM lifeos_private.sqlite_snapshots WHERE owner_id = %s"
LOCK_SNAPSHOT = f"{SELECT_SNAPSHOT} FOR UPDATE"
# Snapshots travel in PostgreSQL's binary format (%b and binary=True): text would send bytea as hex, twice the size.
INSERT_SNAPSHOT = """
    INSERT INTO lifeos_private.sqlite_snapshots (owner_id, database_bytes)
    VALUES (%s, %b) ON CONFLICT (owner_id) DO NOTHING
"""
UPDATE_SNAPSHOT = "UPDATE lifeos_private.sqlite_snapshots SET database_bytes = %b WHERE owner_id = %s"


class SnapshotTooLarge(ValueError):
    def __init__(self):
        super().__init__("云端资料超过当前支持的 64 MiB 上限。")


def _connect_postgres(dsn: str):
    import psycopg
    from psycopg.conninfo import conninfo_to_dict

    sslmode = conninfo_to_dict(dsn).get("sslmode", "require")
    if sslmode not in {"require", "verify-ca", "verify-full"}:
        raise ValueError("云端数据库必须通过 TLS 连接。")
    connection = psycopg.connect(dsn, sslmode=sslmode, prepare_threshold=None)
    connection.isolation_level = psycopg.IsolationLevel.READ_COMMITTED
    return connection


@dataclass
class SnapshotWorkspace:
    path: Path
    _write: bool
    _save_requested: bool = field(default=False, init=False)

    def save(self):
        if not self._write:
            raise RuntimeError("读取资料时不能保存更改。")
        self._save_requested = True


class SnapshotStore:
    def __init__(self, dsn: str):
        self._dsn = dsn

    @contextmanager
    def workspace(self, owner_id: str, *, write: bool) -> Iterator[SnapshotWorkspace]:
        owner = UUID(owner_id)
        selection = LOCK_SNAPSHOT if write else SELECT_SNAPSHOT
        with TemporaryDirectory(prefix="lifeos-cloud-") as directory:
            data_dir = Path(directory)
            with closing(_connect_postgres(self._dsn)) as connection:
                row = connection.execute(selection, (owner,), binary=True).fetchone()
                if row is None and write:
                    path = initialize_database(data_dir)
                    inserted = connection.execute(INSERT_SNAPSHOT, (owner, path.read_bytes()))
                    if inserted.rowcount == 0:
                        # The conflicting first writer committed before this statement.
                        row = connection.execute(LOCK_SNAPSHOT, (owner,), binary=True).fetchone()
                        if row is None:
                            raise RuntimeError("无法锁定云端资料。")

                path = data_dir / DATABASE_FILENAME
                if row is not None:
                    database_bytes = row[0]
                    if len(database_bytes) > MAX_DATABASE_BYTES:
                        raise SnapshotTooLarge()
                    path.write_bytes(database_bytes)

                workspace = SnapshotWorkspace(initialize_database(data_dir), write)
                yield workspace

                if workspace._save_requested:
                    if workspace.path.stat().st_size > MAX_DATABASE_BYTES:
                        raise SnapshotTooLarge()
                    connection.execute(UPDATE_SNAPSHOT, (workspace.path.read_bytes(), owner))
                    connection.commit()
                else:
                    connection.rollback()
