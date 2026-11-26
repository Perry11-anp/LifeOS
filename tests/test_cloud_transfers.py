from contextlib import closing
from io import BytesIO
import os
import unittest
from unittest.mock import Mock, call, patch
from uuid import UUID, uuid4

from cloud.store import _connect_postgres
from cloud.transfers import (
    CHUNK_BYTES,
    DELETE_DOWNLOAD,
    DELETE_EXPIRED,
    DELETE_UPLOAD,
    INSERT_DOWNLOAD,
    LOCK_UPLOAD,
    MAX_PARTS,
    SELECT_DOWNLOAD_PART,
    SELECT_UPLOAD_PART,
    SELECT_UPLOAD_PARTS,
    UPSERT_UPLOAD,
    TransferError,
    TransferStore,
    TransferTooLarge,
)


class TransferStoreTests(unittest.TestCase):
    def setUp(self):
        self.owner = uuid4()
        self.transfer = uuid4()
        self.connection = Mock()
        self.connect = patch("cloud.transfers._connect_postgres", return_value=self.connection)
        self.connect.start()
        self.addCleanup(self.connect.stop)
        self.store = TransferStore("unused test DSN")

    def test_upload_validates_bounds_before_connecting(self):
        with self.assertRaises(TransferError):
            self.store.put_upload(str(self.owner), str(self.transfer), MAX_PARTS, b"part")
        with self.assertRaises(TransferTooLarge):
            self.store.put_upload(str(self.owner), str(self.transfer), MAX_PARTS - 1, b"x" * CHUNK_BYTES)
        with self.assertRaises(TransferError):
            self.store.put_upload(str(self.owner), str(self.transfer), 0, b"")
        self.connection.execute.assert_not_called()

    def test_upload_cleans_expires_then_serializes_retried_part(self):
        self.store.put_upload(str(self.owner), str(self.transfer), 0, b"part")
        self.assertEqual(self.connection.mock_calls, [
            call.execute(DELETE_EXPIRED),
            call.commit(),
            call.execute(LOCK_UPLOAD, (f"lifeos-upload:{self.owner}:{self.transfer}",)),
            call.execute(UPSERT_UPLOAD, (self.owner, self.transfer, 0, b"part")),
            call.commit(),
            call.close(),
        ])

    def test_take_requires_contiguous_count_before_writing(self):
        self.connection.execute.return_value.fetchall.return_value = [(0,), (2,)]
        output = BytesIO()
        with self.assertRaises(TransferError):
            self.store.take_upload(str(self.owner), str(self.transfer), 2, output)
        self.assertEqual(output.getvalue(), b"")
        self.connection.commit.assert_not_called()
        self.connection.close.assert_called_once_with()

    def test_take_streams_in_order_and_commits_deletion(self):
        self.connection.execute.return_value.fetchall.return_value = [(0,), (1,)]
        self.connection.execute.return_value.fetchone.side_effect = [(b"first",), (b"second",)]
        output = BytesIO()

        result = self.store.take_upload(str(self.owner), str(self.transfer), 2, output)

        self.assertEqual((result, output.getvalue()), (11, b"firstsecond"))
        self.assertEqual(self.connection.execute.call_args_list, [
            call(LOCK_UPLOAD, (f"lifeos-upload:{self.owner}:{self.transfer}",)),
            call(SELECT_UPLOAD_PARTS, (self.owner, self.transfer)),
            call(SELECT_UPLOAD_PART, (self.owner, self.transfer, 0)),
            call(SELECT_UPLOAD_PART, (self.owner, self.transfer, 1)),
            call(DELETE_UPLOAD, (self.owner, self.transfer)),
        ])
        self.connection.commit.assert_called_once_with()

    def test_failed_output_does_not_consume_parts(self):
        self.connection.execute.return_value.fetchall.return_value = [(0,)]
        self.connection.execute.return_value.fetchone.return_value = (b"part",)
        output = Mock(spec=BytesIO)
        output.write.side_effect = OSError("failed")

        with self.assertRaises(OSError):
            self.store.take_upload(str(self.owner), str(self.transfer), 1, output)

        self.assertNotIn(call(DELETE_UPLOAD, (self.owner, self.transfer)), self.connection.execute.call_args_list)
        self.connection.commit.assert_not_called()

    def test_download_stages_chunks_and_queries_with_owner(self):
        full, tail = b"a" * CHUNK_BYTES, b"tail"
        transfer_id, count = self.store.stage_download(str(self.owner), BytesIO(full + tail))

        self.assertEqual(count, 2)
        self.assertEqual(self.connection.execute.call_args_list, [
            call(DELETE_EXPIRED),
            call(INSERT_DOWNLOAD, (self.owner, UUID(transfer_id), 0, full)),
            call(INSERT_DOWNLOAD, (self.owner, UUID(transfer_id), 1, tail)),
        ])
        self.assertEqual(self.connection.commit.call_count, 2)

        self.connection.execute.return_value.fetchone.side_effect = [(tail,), None]
        self.assertEqual(self.store.get_download(str(self.owner), transfer_id, 1), tail)
        other = uuid4()
        self.assertIsNone(self.store.get_download(str(other), transfer_id, 1))
        self.connection.execute.assert_called_with(SELECT_DOWNLOAD_PART, (other, UUID(transfer_id), 1))

    def test_release_download_deletes_only_that_owners_staged_parts(self):
        self.store.release_download(str(self.owner), str(self.transfer))

        self.assertEqual(self.connection.mock_calls, [
            call.execute(DELETE_DOWNLOAD, (self.owner, self.transfer)),
            call.commit(),
            call.close(),
        ])


@unittest.skipUnless(os.environ.get("LIFEOS_TEST_POSTGRES_DSN"), "requires an isolated migrated PostgreSQL database")
class TransferPostgresTests(unittest.TestCase):
    def test_transfers_are_private_and_consumed_only_once(self):
        dsn = os.environ["LIFEOS_TEST_POSTGRES_DSN"]
        store = TransferStore(dsn)
        owner, other, transfer = uuid4(), uuid4(), uuid4()

        try:
            store.put_upload(str(owner), str(transfer), 1, b"second")
            store.put_upload(str(owner), str(transfer), 0, b"old")
            store.put_upload(str(owner), str(transfer), 0, b"first")
            with self.assertRaises(TransferError):
                store.take_upload(str(other), str(transfer), 2, BytesIO())
            output = BytesIO()
            self.assertEqual(store.take_upload(str(owner), str(transfer), 2, output), 11)
            self.assertEqual(output.getvalue(), b"firstsecond")
            with self.assertRaises(TransferError):
                store.take_upload(str(owner), str(transfer), 2, BytesIO())

            transfer_id, parts = store.stage_download(str(owner), BytesIO(b"firstsecond"))
            self.assertEqual(parts, 1)
            self.assertIsNone(store.get_download(str(other), transfer_id, 0))
            store.release_download(str(other), transfer_id)
            self.assertEqual(store.get_download(str(owner), transfer_id, 0), b"firstsecond")
            store.put_upload(str(owner), transfer_id, 0, b"new upload")
            store.release_download(str(owner), transfer_id)
            self.assertIsNone(store.get_download(str(owner), transfer_id, 0))
            self.assertEqual(store.take_upload(str(owner), transfer_id, 1, BytesIO()), 10)
        finally:
            with closing(_connect_postgres(dsn)) as connection:
                connection.execute("DELETE FROM lifeos_private.transfer_parts WHERE owner_id = %s", (owner,))
                connection.commit()
