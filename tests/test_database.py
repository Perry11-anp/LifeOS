from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend.database import MIGRATIONS, add_action, connect, initialize_database, list_actions
from backend.settings import SUMMARY_MODULES, read_settings


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database_path = initialize_database(Path(temporary.name) / "profile")
        self.day = "2026-11-22"

    def test_database_is_empty_when_created_and_retains_data_on_reopen(self):
        self.assertEqual(list_actions(self.database_path, self.day), [])
        original = add_action(self.database_path, "取快递", self.day)
        self.assertEqual(initialize_database(self.database_path.parent), self.database_path)
        self.assertEqual(list_actions(self.database_path, self.day), [original])
        with closing(connect(self.database_path)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_existing_annual_goal_gets_empty_priority_on_upgrade(self):
        data_dir = self.database_path.parent / "previous"
        with patch("backend.database.MIGRATIONS", MIGRATIONS[:7]):
            database = initialize_database(data_dir)
        with closing(connect(database)) as connection, connection:
            connection.execute("INSERT INTO annual_goals (year, title) VALUES (2026, 'Existing')")
        initialize_database(data_dir)
        with closing(connect(database)) as connection:
            goal = connection.execute("SELECT title, priority FROM annual_goals").fetchone()
            self.assertEqual(tuple(goal), ("Existing", ""))

    def test_boards_chosen_before_the_journal_gain_it_on_upgrade(self):
        for name, stored, expected in (
            ("chosen", '["dreams", "health"]', ["dreams", "health", "journal"]), ("none", "[]", ["journal"]), ("default", None, None),
        ):
            with self.subTest(name=name):
                data_dir = self.database_path.parent / name
                with patch("backend.database.MIGRATIONS", MIGRATIONS[:11]):
                    database = initialize_database(data_dir)
                action = add_action(database, "取快递", self.day)
                if stored:
                    with closing(connect(database)) as connection, connection:
                        connection.execute("INSERT INTO settings VALUES ('homeSummaries', ?)", (stored,))
                initialize_database(data_dir)
                self.assertEqual(list_actions(database, self.day), [action])
                self.assertEqual(read_settings(database)["homeSummaries"], expected or list(SUMMARY_MODULES))

    def test_upgrade_applies_next_migration_and_keeps_existing_actions(self):
        action = add_action(self.database_path, "取快递", self.day)
        next_migration = ("ALTER TABLE actions ADD COLUMN notes TEXT NOT NULL DEFAULT ''",)
        with patch("backend.database.MIGRATIONS", (*MIGRATIONS, next_migration)):
            initialize_database(self.database_path.parent)

        with closing(connect(self.database_path)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS) + 1)
            self.assertEqual(connection.execute("SELECT notes FROM actions").fetchone()[0], "")
        self.assertEqual(list_actions(self.database_path, self.day), [action])

    def test_v1_profile_preserves_completed_temporary_action_on_upgrade(self):
        data_dir = self.database_path.parent / "v1"
        with patch("backend.database.MIGRATIONS", MIGRATIONS[:1]):
            database = initialize_database(data_dir)
        with closing(connect(database)) as connection, connection:
            connection.execute(
                "INSERT INTO actions (id, title, scheduled_date, completed) VALUES (7, ?, ?, 1)",
                ("取快递", self.day),
            )

        self.assertEqual(initialize_database(data_dir), database)
        self.assertEqual(list_actions(database, self.day), [
            {"id": 7, "title": "取快递", "date": self.day, "completed": True},
        ])
        with closing(connect(database)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_failed_upgrade_rolls_back_schema_and_version(self):
        action = add_action(self.database_path, "取快递", self.day)
        migrations = (
            *MIGRATIONS,
            ("CREATE TABLE extra (id INTEGER)",),
            ("ALTER TABLE nonexistent ADD COLUMN impossible INTEGER",),
        )
        with patch("backend.database.MIGRATIONS", migrations), self.assertRaises(sqlite3.OperationalError):
            initialize_database(self.database_path.parent)

        with closing(connect(self.database_path)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name = 'extra'").fetchone())
        self.assertEqual(list_actions(self.database_path, self.day), [action])

    def test_newer_version_is_refused_and_retained(self):
        action = add_action(self.database_path, "取快递", self.day)
        version = len(MIGRATIONS) + 1
        with closing(connect(self.database_path)) as connection:
            connection.execute(f"PRAGMA user_version = {version}")

        with self.assertRaisesRegex(RuntimeError, str(version)):
            initialize_database(self.database_path.parent)

        with closing(connect(self.database_path)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], version)
        self.assertEqual(list_actions(self.database_path, self.day), [action])
