from contextlib import closing
from typing import BinaryIO
from uuid import UUID, uuid4

from .store import MAX_DATABASE_BYTES, _connect_postgres


CHUNK_BYTES = 2 * 1024 * 1024
MAX_TRANSFER_BYTES = MAX_DATABASE_BYTES + 1024 * 1024
MAX_PARTS = (MAX_TRANSFER_BYTES + CHUNK_BYTES - 1) // CHUNK_BYTES

DELETE_EXPIRED = "DELETE FROM lifeos_private.transfer_parts WHERE expires_at <= CURRENT_TIMESTAMP"
LOCK_UPLOAD = "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))"
UPSERT_UPLOAD = """
    INSERT INTO lifeos_private.transfer_parts (owner_id, transfer_id, direction, part_index, payload)
    VALUES (%s, %s, 'upload', %s, %s)
    ON CONFLICT (owner_id, transfer_id, direction, part_index) DO UPDATE
    SET payload = excluded.payload, expires_at = excluded.expires_at
"""
SELECT_UPLOAD_PARTS = """
    SELECT part_index FROM lifeos_private.transfer_parts
    WHERE owner_id = %s AND transfer_id = %s AND direction = 'upload' AND expires_at > CURRENT_TIMESTAMP
    ORDER BY part_index FOR UPDATE
"""
SELECT_UPLOAD_PART = """
    SELECT payload FROM lifeos_private.transfer_parts
    WHERE owner_id = %s AND transfer_id = %s AND direction = 'upload' AND part_index = %s
"""
DELETE_UPLOAD = """
    DELETE FROM lifeos_private.transfer_parts
    WHERE owner_id = %s AND transfer_id = %s AND direction = 'upload'
"""
INSERT_DOWNLOAD = """
    INSERT INTO lifeos_private.transfer_parts (owner_id, transfer_id, direction, part_index, payload)
    VALUES (%s, %s, 'download', %s, %s)
"""
SELECT_DOWNLOAD_PART = """
    SELECT payload FROM lifeos_private.transfer_parts
    WHERE owner_id = %s AND transfer_id = %s AND direction = 'download' AND part_index = %s
          AND expires_at > CURRENT_TIMESTAMP
"""
DELETE_DOWNLOAD = """
    DELETE FROM lifeos_private.transfer_parts
    WHERE owner_id = %s AND transfer_id = %s AND direction = 'download'
"""


class TransferError(ValueError):
    pass


class TransferTooLarge(TransferError):
    def __init__(self):
        super().__init__("云端备份超过当前支持的上传或下载大小。")


def _check_index(index: int):
    if type(index) is not int or not 0 <= index < MAX_PARTS:
        raise TransferError("备份分片编号无效。")


def _lock_upload(connection, owner: UUID, transfer: UUID):
    connection.execute(LOCK_UPLOAD, (f"lifeos-upload:{owner}:{transfer}",))


def _clean_expired(connection):
    connection.execute(DELETE_EXPIRED)
    # Release expired row locks before acquiring any per-transfer locks.
    connection.commit()


class TransferStore:
    def __init__(self, dsn: str):
        self._dsn = dsn

    def put_upload(self, owner: str, transfer_id: str, index: int, content: bytes):
        _check_index(index)
        if not content:
            raise TransferError("备份分片为空。")
        if len(content) > min(CHUNK_BYTES, MAX_TRANSFER_BYTES - index * CHUNK_BYTES):
            raise TransferTooLarge()

        owner_id, transfer = UUID(str(owner)), UUID(str(transfer_id))
        with closing(_connect_postgres(self._dsn)) as connection:
            _clean_expired(connection)
            _lock_upload(connection, owner_id, transfer)
            connection.execute(UPSERT_UPLOAD, (owner_id, transfer, index, content))
            connection.commit()

    def take_upload(self, owner: str, transfer_id: str, parts: int, output: BinaryIO) -> int:
        if type(parts) is not int or not 1 <= parts <= MAX_PARTS:
            raise TransferError("备份分片数量无效。")

        owner_id, transfer = UUID(str(owner)), UUID(str(transfer_id))
        with closing(_connect_postgres(self._dsn)) as connection:
            _lock_upload(connection, owner_id, transfer)
            available = connection.execute(SELECT_UPLOAD_PARTS, (owner_id, transfer)).fetchall()
            if [row[0] for row in available] != list(range(parts)):
                raise TransferError("备份分片不完整，请重新上传。")

            total = 0
            for index in range(parts):
                content = connection.execute(SELECT_UPLOAD_PART, (owner_id, transfer, index)).fetchone()[0]
                total += len(content)
                if total > MAX_TRANSFER_BYTES:
                    raise TransferTooLarge()
                if output.write(content) != len(content):
                    raise OSError("写入备份分片失败。")

            connection.execute(DELETE_UPLOAD, (owner_id, transfer))
            connection.commit()
            return total

    def stage_download(self, owner: str, input: BinaryIO) -> tuple[str, int]:
        owner_id, transfer = UUID(str(owner)), uuid4()
        with closing(_connect_postgres(self._dsn)) as connection:
            _clean_expired(connection)
            total = 0
            parts = 0
            while content := input.read(CHUNK_BYTES):
                total += len(content)
                if total > MAX_TRANSFER_BYTES or parts >= MAX_PARTS:
                    raise TransferTooLarge()
                connection.execute(INSERT_DOWNLOAD, (owner_id, transfer, parts, content))
                parts += 1
            if parts == 0:
                raise TransferError("备份文件为空。")
            connection.commit()
        return str(transfer), parts

    def get_download(self, owner: str, transfer_id: str, index: int) -> bytes | None:
        _check_index(index)
        owner_id, transfer = UUID(str(owner)), UUID(str(transfer_id))
        with closing(_connect_postgres(self._dsn)) as connection:
            row = connection.execute(SELECT_DOWNLOAD_PART, (owner_id, transfer, index)).fetchone()
            return None if row is None else row[0]

    def release_download(self, owner: str, transfer_id: str):
        owner_id, transfer = UUID(str(owner)), UUID(str(transfer_id))
        with closing(_connect_postgres(self._dsn)) as connection:
            connection.execute(DELETE_DOWNLOAD, (owner_id, transfer))
            connection.commit()
