from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import Mock, call, patch
from uuid import uuid4

from backend.database import DATABASE_FILENAME, MIGRATIONS, add_action, connect, list_actions, migrate
from cloud.store import (
    INSERT_SNAPSHOT,
    LOCK_SNAPSHOT,
    SELECT_SNAPSHOT,
    UPDATE_SNAPSHOT,
    SnapshotStore,
    SnapshotTooLarge,
    _connect_postgres,
)


TODAY = date(2026, 11, 26).isoformat()


class SnapshotStoreTests(unittest.TestCase):
    def setUp(self):
        self.owner = uuid4()
        self.connection = Mock()
        mocked_connect = patch("cloud.store._connect_postgres", return_value=self.connection)
        mocked_connect.start()
        self.addCleanup(mocked_connect.stop)
        self.store = SnapshotStore("unused test DSN")

        with TemporaryDirectory() as directory:
            path = Path(directory) / DATABASE_FILENAME
            with closing(connect(path)) as sqlite, sqlite:
                migrate(sqlite, 1)
                sqlite.execute("INSERT INTO actions (title, scheduled_date) VALUES (?, ?)", ("旧记录", TODAY))
            self.old_snapshot = path.read_bytes()

    def test_reads_migrate_a_private_copy_and_never_write_back(self):
        self.connection.execute.return_value.fetchone.return_value = (self.old_snapshot,)

        with self.store.workspace(str(self.owner), write=False) as workspace:
            first_path = workspace.path
            with closing(connect(first_path)) as sqlite:
                self.assertEqual(sqlite.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            self.assertEqual([action["title"] for action in list_actions(first_path, TODAY)], ["旧记录"])
            with self.assertRaises(RuntimeError):
                workspace.save()

        self.assertFalse(first_path.exists())
        self.connection.execute.assert_called_once_with(SELECT_SNAPSHOT, (self.owner,), binary=True)
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_save_commits_existing_records_and_new_edit(self):
        self.connection.execute.return_value.fetchone.return_value = (self.old_snapshot,)

        with self.store.workspace(str(self.owner), write=True) as workspace:
            add_action(workspace.path, "新记录", TODAY)
            workspace.save()
            self.connection.commit.assert_not_called()

        self.assertEqual(self.connection.execute.call_args_list[0], call(LOCK_SNAPSHOT, (self.owner,), binary=True))
        statement, (snapshot, owner) = self.connection.execute.call_args.args
        self.assertEqual((statement, owner), (UPDATE_SNAPSHOT, self.owner))
        with TemporaryDirectory() as directory:
            path = Path(directory) / DATABASE_FILENAME
            path.write_bytes(snapshot)
            titles = {action["title"] for action in list_actions(path, TODAY)}
        self.assertEqual(titles, {"旧记录", "新记录"})
        self.connection.commit.assert_called_once_with()

    def test_concurrent_initialization_reloads_the_winning_snapshot(self):
        self.connection.execute.return_value.fetchone.side_effect = [None, (self.old_snapshot,)]
        self.connection.execute.return_value.rowcount = 0

        with self.store.workspace(str(self.owner), write=True) as workspace:
            self.assertEqual([action["title"] for action in list_actions(workspace.path, TODAY)], ["旧记录"])
            workspace.save()

        statements = [invocation.args[0] for invocation in self.connection.execute.call_args_list]
        self.assertEqual(statements, [LOCK_SNAPSHOT, INSERT_SNAPSHOT, LOCK_SNAPSHOT, UPDATE_SNAPSHOT])
        self.connection.commit.assert_called_once_with()

    def test_first_write_without_save_rolls_back_seed(self):
        self.connection.execute.return_value.fetchone.return_value = None
        self.connection.execute.return_value.rowcount = 1

        with self.store.workspace(str(self.owner), write=True) as workspace:
            self.assertEqual(list_actions(workspace.path, TODAY), [])
            add_action(workspace.path, "未保存", TODAY)

        statements = [invocation.args[0] for invocation in self.connection.execute.call_args_list]
        self.assertEqual(statements, [LOCK_SNAPSHOT, INSERT_SNAPSHOT])
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_failure_after_save_and_oversize_snapshots_never_commit(self):
        self.connection.execute.return_value.fetchone.return_value = (self.old_snapshot,)

        with self.assertRaisesRegex(RuntimeError, "中断"):
            with self.store.workspace(str(self.owner), write=True) as workspace:
                workspace.save()
                raise RuntimeError("中断")

        with patch("cloud.store.MAX_DATABASE_BYTES", len(self.old_snapshot)):
            with self.assertRaises(SnapshotTooLarge):
                with self.store.workspace(str(self.owner), write=True) as workspace:
                    workspace.save()

        with patch("cloud.store.MAX_DATABASE_BYTES", 1):
            with self.assertRaises(SnapshotTooLarge):
                with self.store.workspace(str(self.owner), write=False):
                    self.fail("an oversized snapshot was loaded")

        self.connection.commit.assert_not_called()
        self.assertFalse(any(invocation.args[0] == UPDATE_SNAPSHOT for invocation in self.connection.execute.call_args_list))


@unittest.skipUnless(os.environ.get("LIFEOS_TEST_POSTGRES_DSN"), "requires an isolated migrated PostgreSQL database")
class SnapshotPostgresTests(unittest.TestCase):
    def test_concurrent_first_writes_on_postgres(self):
        dsn = os.environ["LIFEOS_TEST_POSTGRES_DSN"]
        owner, other = uuid4(), uuid4()
        store = SnapshotStore(dsn)
        start = Barrier(2)

        def write(title):
            start.wait(timeout=10)
            with store.workspace(str(owner), write=True) as workspace:
                add_action(workspace.path, title, TODAY)
                workspace.save()

        try:
            with ThreadPoolExecutor(max_workers=2) as executor:
                list(executor.map(write, ["手机", "电脑"]))
            with store.workspace(str(owner), write=False) as workspace:
                self.assertEqual({row["title"] for row in list_actions(workspace.path, TODAY)}, {"手机", "电脑"})
            with store.workspace(str(other), write=False) as workspace:
                self.assertEqual(list_actions(workspace.path, TODAY), [])
        finally:
            with closing(_connect_postgres(dsn)) as connection:
                connection.execute("DELETE FROM lifeos_private.sqlite_snapshots WHERE owner_id = %s", (owner,))
                connection.commit()
