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

from psycopg import Rollback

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


class Transaction:
    """Stands in for psycopg's transaction block: it commits, or rolls back when the block raised."""

    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        (self.connection.commit if kind is None else self.connection.rollback)()
        return kind is Rollback


class SnapshotStoreTests(unittest.TestCase):
    def setUp(self):
        self.owner = uuid4()
        self.connection = Mock()
        self.connection.transaction.side_effect = lambda: Transaction(self.connection)
        mocked_pool = patch("psycopg_pool.ConnectionPool")
        self.pool_class = mocked_pool.start()
        self.lent = self.pool_class.return_value.connection.return_value
        self.addCleanup(mocked_pool.stop)
        self.lent.__enter__.return_value = self.connection
        self.store = SnapshotStore("host=db.invalid")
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
            # The connection went back to the pool before the request was handled.
            self.lent.__exit__.assert_called_once()

        self.assertFalse(first_path.exists())
        self.connection.execute.assert_called_once_with(SELECT_SNAPSHOT, (None, self.owner), binary=True)
        self.connection.transaction.assert_not_called()

    def test_connections_use_tls(self):
        self.connection.execute.return_value.fetchone.return_value = ("7", self.old_snapshot)
        for dsn, sslmode in (("host=db.invalid", "require"), ("host=db.invalid sslmode=verify-full", "verify-full")):
            with SnapshotStore(dsn).workspace(str(self.owner), write=False):
                self.assertEqual(self.pool_class.call_args.kwargs["kwargs"]["sslmode"], sslmode)

        with self.assertRaisesRegex(ValueError, "TLS"):
            with SnapshotStore("host=db.invalid sslmode=prefer").workspace(str(self.owner), write=False):
                self.fail("connected without TLS")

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
    def setUp(self):
        self.dsn = os.environ["LIFEOS_TEST_POSTGRES_DSN"]
        self.owner = str(uuid4())
        self.addCleanup(self.delete_snapshot)

    def delete_snapshot(self):
        with closing(_connect_postgres(self.dsn)) as connection:
            connection.execute("DELETE FROM lifeos_private.sqlite_snapshots WHERE owner_id = %s", (self.owner,))
            connection.commit()

    def value(self, query, params=None):
        with closing(_connect_postgres(self.dsn)) as connection:
            return connection.execute(query, params).fetchone()[0]

    def warm_function(self):
        store = SnapshotStore(self.dsn)
        self.addCleanup(store.close)
        return store

    def write(self, store, title):
        with store.workspace(self.owner, write=True) as workspace:
            add_action(workspace.path, title, TODAY)
            workspace.save()

    def titles(self, store, owner=None):
        with store.workspace(owner or self.owner, write=False) as workspace:
            return {row["title"] for row in list_actions(workspace.path, TODAY)}

    def test_concurrent_first_writes_on_postgres(self):
        store = self.warm_function()
        start = Barrier(2)

        def write(title):
            start.wait(timeout=10)
            self.write(store, title)

        with ThreadPoolExecutor(max_workers=2) as executor:
            list(executor.map(write, ["手机", "电脑"]))
        self.assertEqual(self.titles(store), {"手机", "电脑"})
        self.assertEqual(self.titles(store, str(uuid4())), set())

    def test_warm_functions_never_lose_each_others_saves(self):
        # Two warm functions, each keeping the snapshot it saw last.
        first, second = self.warm_function(), self.warm_function()
        self.write(first, "早餐")
        self.assertEqual((self.titles(first), self.titles(second)), ({"早餐"}, {"早餐"}))

        with ThreadPoolExecutor(max_workers=1) as executor:
            with first.workspace(self.owner, write=True) as workspace:
                add_action(workspace.path, "午餐", TODAY)
                workspace.save()
                # The second function asks for the snapshot it kept while the first is saving over it.
                waiting = executor.submit(self.write, second, "晚餐")
                deadline = monotonic() + 10
                while not self.value("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
                                     "AND query LIKE '%sqlite_snapshots%'"):
                    self.assertLess(monotonic(), deadline, "the second save did not wait for the first")
                    sleep(0.02)
            waiting.result(timeout=10)
        self.assertEqual((self.titles(first), self.titles(second)), ({"早餐", "午餐", "晚餐"},) * 2)

    def test_connections_closed_by_the_database_are_replaced(self):
        since = self.value("SELECT clock_timestamp()")
        store = self.warm_function()
        self.write(store, "早餐")

        # After a long pause, the database may have closed the connections a warm function kept.
        closed = self.value("""
            SELECT count(pg_terminate_backend(pid, 5000)) FROM pg_stat_activity
            WHERE backend_start > %s AND usename = current_user AND pid <> pg_backend_pid()
        """, (since,))
        self.assertGreater(closed, 0)
        self.write(store, "午餐")
        self.assertEqual(self.titles(store), {"早餐", "午餐"})
