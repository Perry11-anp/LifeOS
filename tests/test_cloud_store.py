from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from time import monotonic, sleep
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
        self.old_snapshot = self.snapshot("旧记录")

    @staticmethod
    def snapshot(*titles):
        with TemporaryDirectory() as directory:
            path = Path(directory) / DATABASE_FILENAME
            with closing(connect(path)) as sqlite, sqlite:
                migrate(sqlite, 1)
                sqlite.executemany("INSERT INTO actions (title, scheduled_date) VALUES (?, ?)",
                                   [(title, TODAY) for title in titles])
            return path.read_bytes()

    def titles(self, *, write=False):
        with self.store.workspace(str(self.owner), write=write) as workspace:
            return [action["title"] for action in list_actions(workspace.path, TODAY)]

    def asked_versions(self):
        return [invocation.args[1][0] for invocation in self.connection.execute.call_args_list
                if invocation.args[0] in (SELECT_SNAPSHOT, LOCK_SNAPSHOT)]

    def test_reads_migrate_a_private_copy_and_never_write_back(self):
        self.connection.execute.return_value.fetchone.return_value = ("7", self.old_snapshot)

        with self.store.workspace(str(self.owner), write=False) as workspace:
            first_path = workspace.path
            with closing(connect(first_path)) as sqlite:
                self.assertEqual(sqlite.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            self.assertEqual([action["title"] for action in list_actions(first_path, TODAY)], ["旧记录"])
            with self.assertRaises(RuntimeError):
                workspace.save()

        self.assertFalse(first_path.exists())
        self.connection.execute.assert_called_once_with(SELECT_SNAPSHOT, (None, self.owner), binary=True)
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_save_commits_existing_records_and_new_edit(self):
        self.connection.execute.return_value.fetchone.side_effect = [("7", self.old_snapshot), ("8",)]

        with self.store.workspace(str(self.owner), write=True) as workspace:
            add_action(workspace.path, "新记录", TODAY)
            workspace.save()
            self.connection.commit.assert_not_called()

        self.assertEqual(self.connection.execute.call_args_list[0], call(LOCK_SNAPSHOT, (None, self.owner), binary=True))
        statement, (snapshot, owner) = self.connection.execute.call_args.args
        self.assertEqual((statement, owner), (UPDATE_SNAPSHOT, self.owner))
        with TemporaryDirectory() as directory:
            path = Path(directory) / DATABASE_FILENAME
            path.write_bytes(snapshot)
            titles = {action["title"] for action in list_actions(path, TODAY)}
        self.assertEqual(titles, {"旧记录", "新记录"})
        self.connection.commit.assert_called_once_with()

    def test_reads_download_the_snapshot_only_after_it_changed(self):
        self.connection.execute.return_value.fetchone.side_effect = [
            ("7", self.old_snapshot), ("7", None), ("9", self.snapshot("旧记录", "电脑")), ("9", None),
        ]

        seen = [self.titles() for _ in range(4)]

        self.assertEqual(seen, [["旧记录"], ["旧记录"], ["旧记录", "电脑"], ["旧记录", "电脑"]])
        self.assertEqual(self.asked_versions(), [None, "7", "7", "9"])

    def test_a_committed_save_is_read_back_without_downloading_it(self):
        self.connection.execute.return_value.fetchone.side_effect = [("7", self.old_snapshot), ("8",), ("8", None)]

        with self.store.workspace(str(self.owner), write=True) as workspace:
            add_action(workspace.path, "新记录", TODAY)
            workspace.save()

        self.assertEqual(self.titles(), ["旧记录", "新记录"])
        self.assertEqual(self.asked_versions(), [None, "8"])

    def test_concurrent_initialization_reloads_the_winning_snapshot(self):
        self.connection.execute.return_value.fetchone.side_effect = [None, ("7", self.old_snapshot), ("8",)]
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
        self.connection.execute.return_value.fetchone.return_value = ("7", self.old_snapshot)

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

    def test_warm_functions_never_lose_each_others_saves(self):
        dsn = os.environ["LIFEOS_TEST_POSTGRES_DSN"]
        owner = str(uuid4())
        # Two warm functions, each keeping the snapshot it saw last.
        first, second = SnapshotStore(dsn), SnapshotStore(dsn)

        def write(store, title):
            with store.workspace(owner, write=True) as workspace:
                add_action(workspace.path, title, TODAY)
                workspace.save()

        def titles(store):
            with store.workspace(owner, write=False) as workspace:
                return {row["title"] for row in list_actions(workspace.path, TODAY)}

        def saves_waiting():
            with closing(_connect_postgres(dsn)) as connection:
                return connection.execute(
                    "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' AND query LIKE '%sqlite_snapshots%'"
                ).fetchone()[0]

        try:
            write(first, "早餐")
            self.assertEqual((titles(first), titles(second)), ({"早餐"}, {"早餐"}))
            with ThreadPoolExecutor(max_workers=1) as executor:
                with first.workspace(owner, write=True) as workspace:
                    add_action(workspace.path, "午餐", TODAY)
                    workspace.save()
                    # The second function asks for the snapshot it kept while the first is saving over it.
                    waiting = executor.submit(write, second, "晚餐")
                    deadline = monotonic() + 10
                    while not saves_waiting():
                        self.assertLess(monotonic(), deadline, "the second save did not wait for the first")
                        sleep(0.02)
                waiting.result(timeout=10)
            self.assertEqual((titles(first), titles(second)), ({"早餐", "午餐", "晚餐"},) * 2)
        finally:
            with closing(_connect_postgres(dsn)) as connection:
                connection.execute("DELETE FROM lifeos_private.sqlite_snapshots WHERE owner_id = %s", (owner,))
                connection.commit()
