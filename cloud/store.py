from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Iterator
from uuid import UUID

from backend.database import DATABASE_FILENAME, initialize_database


# Backup and restore can hold both databases, archive copies and a rollback journal in /tmp.
MAX_DATABASE_BYTES = 64 * 1024 * 1024

# Every update writes a new row version stamped with its transaction in xmin, so xmin versions a snapshot. A warm
# function keeps the snapshot it saw last and PostgreSQL sends the bytes only when the version differs from it.
SELECT_SNAPSHOT = """
    SELECT xmin::text, CASE WHEN xmin::text = %s THEN NULL ELSE database_bytes END
    FROM lifeos_private.sqlite_snapshots WHERE owner_id = %s
"""
LOCK_SNAPSHOT = f"{SELECT_SNAPSHOT} FOR UPDATE"
# Snapshots travel in PostgreSQL's binary format (%b and binary=True): text would send bytea as hex, twice the size.
INSERT_SNAPSHOT = """
    INSERT INTO lifeos_private.sqlite_snapshots (owner_id, database_bytes)
    VALUES (%s, %b) ON CONFLICT (owner_id) DO NOTHING
"""
UPDATE_SNAPSHOT = """
    UPDATE lifeos_private.sqlite_snapshots SET database_bytes = %b WHERE owner_id = %s RETURNING xmin::text
"""


class SnapshotTooLarge(ValueError):
    def __init__(self):
        super().__init__("云端资料超过当前支持的 64 MiB 上限。")


def _connection_options(dsn: str) -> dict:
    from psycopg.conninfo import conninfo_to_dict

    sslmode = conninfo_to_dict(dsn).get("sslmode", "require")
    if sslmode not in {"require", "verify-ca", "verify-full"}:
        raise ValueError("云端数据库必须通过 TLS 连接。")
    return {"sslmode": sslmode, "prepare_threshold": None}


def _read_committed(connection):
    import psycopg

    # A locked read then waits for a concurrent save and sees what it saved.
    connection.isolation_level = psycopg.IsolationLevel.READ_COMMITTED


def _check_alive(connection):
    # A plain query, which Supabase's transaction pooler passes through like any other.
    connection.execute("SELECT 1")


def _connect_postgres(dsn: str):
    import psycopg

    connection = psycopg.connect(dsn, **_connection_options(dsn))
    _read_committed(connection)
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


def _open_copy(data_dir: Path, content: bytes | None, write: bool) -> SnapshotWorkspace:
    # Each request works on its own copy, so the snapshot kept for later requests never changes.
    if content is not None:
        (data_dir / DATABASE_FILENAME).write_bytes(content)
    return SnapshotWorkspace(initialize_database(data_dir), write)


class SnapshotStore:
    def __init__(self, dsn: str):
        self._dsn = dsn
        self._pool = None
        self._pool_lock = Lock()
        # The latest version and bytes seen of each owner's snapshot, shared by the requests of a warm function.
        self._known: dict[UUID, tuple[str, bytes]] = {}

    def _connection(self):
        with self._pool_lock:
            if self._pool is None:
                from psycopg_pool import ConnectionPool

                # A warm function keeps its connections, so a request skips the TLS handshake and login. Each one is
                # checked before use, as the database may have closed it while the function was idle.
                self._pool = ConnectionPool(
                    self._dsn, kwargs={**_connection_options(self._dsn), "autocommit": True},
                    configure=_read_committed, check=_check_alive, min_size=1, max_size=8, timeout=10, open=True,
                )
        return self._pool.connection()

    def close(self):
        with self._pool_lock:
            if self._pool is not None:
                self._pool.close()
                self._pool = None

    def _snapshot(self, connection, query: str, owner: UUID) -> bytes | None:
        known = self._known.get(owner)
        row = connection.execute(query, (known[0] if known else None, owner), binary=True).fetchone()
        if row is None:
            return None
        version, content = row
        if content is None:  # Unchanged since this function last saw it.
            return known[1]
        if len(content) > MAX_DATABASE_BYTES:
            raise SnapshotTooLarge()
        self._known[owner] = (version, content)
        return content

    @contextmanager
    def workspace(self, owner_id: str, *, write: bool) -> Iterator[SnapshotWorkspace]:
        owner = UUID(owner_id)
        with TemporaryDirectory(prefix="lifeos-cloud-") as directory:
            data_dir = Path(directory)
            if not write:
                # A single statement needs no transaction, and the connection is free while the request is handled.
                with self._connection() as connection:
                    content = self._snapshot(connection, SELECT_SNAPSHOT, owner)
                yield _open_copy(data_dir, content, write=False)
                return

            from psycopg import Rollback

            saved = None
            with self._connection() as connection, connection.transaction():
                content = self._snapshot(connection, LOCK_SNAPSHOT, owner)
                if content is None:
                    seed = initialize_database(data_dir).read_bytes()
                    if connection.execute(INSERT_SNAPSHOT, (owner, seed)).rowcount == 0:
                        # The conflicting first writer committed before this statement.
                        content = self._snapshot(connection, LOCK_SNAPSHOT, owner)
                        if content is None:
                            raise RuntimeError("无法锁定云端资料。")

                workspace = _open_copy(data_dir, content, write=True)
                yield workspace

                if not workspace._save_requested:
                    raise Rollback()  # Also undoes the seed of a first write.
                if workspace.path.stat().st_size > MAX_DATABASE_BYTES:
                    raise SnapshotTooLarge()
                content = workspace.path.read_bytes()
                (version,) = connection.execute(UPDATE_SNAPSHOT, (content, owner)).fetchone()
                saved = version, content
            if saved:
                self._known[owner] = saved  # Committed by now.
