from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend.api_validation import ApiError
from backend.backup import export_backup, replace_records, verified_backup
from backend.database import MIGRATIONS, connect, initialize_database
from backend.health import delete_health_record
from backend.plan_api import read_resource, write_resource


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = initialize_database(self.root / "profile")
        self.today = date(2026, 11, 22)

    def read(self, resource, day=None):
        return read_resource(self.path, self.today, f"/api/{resource}", f"date={day}" if day else "")

    def write(self, resource, values, method="POST"):
        return write_resource(self.path, self.today, f"/api/{resource}", method, values)

    def schedule(self, days=7):
        return self.write("health-schedules", {"name": "慢跑", "startsOn": "2026-11-22", "intervalDays": days})

    def update(self, schedule, original, **changes):
        return self.write("health-occurrence", {
            "scheduleId": schedule["id"], "originalDate": original, **changes,
        }, "PATCH")

    def test_a05_measurements_stay_in_history_and_occurrence_is_completed_once(self):
        for day, value in (("2026-11-20", 7075), ("2026-11-22", 7030)):
            self.write("health-records", {"kind": "weight", "date": day, "value": value})
        self.assertNotIn("healthActivities", self.read("actions"))
        schedule = self.schedule()
        for _ in range(2):
            self.assertEqual(len(self.read("actions")["healthActivities"]), 1)
        with closing(connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM health_occurrences").fetchone()[0], 0)
        self.update(schedule, "2026-11-22", performedOn="2026-11-22", minutes=30)
        self.update(schedule, "2026-11-22", performedOn="2026-11-22", minutes=25)
        home, = self.read("actions")["healthActivities"]
        self.assertEqual(home["minutes"], 25)
        records = self.read("health-records")["records"]
        self.assertEqual([record["value"] for record in records if record["kind"] == "exercise"], [25])
        self.assertEqual([record["value"] for record in records if record["kind"] == "weight"], [7030, 7075])
        next_week, = self.read("actions", "2026-11-29")["healthActivities"]
        self.assertIsNone(next_week["minutes"])

    def test_reschedule_preserves_other_occurrences_and_rejects_invalid_dates(self):
        schedule = self.schedule()
        self.update(schedule, "2026-11-22", date="2026-11-23")
        self.assertNotIn("healthActivities", self.read("actions"))
        moved, = self.read("actions", "2026-11-23")["healthActivities"]
        self.assertEqual(moved["originalDate"], "2026-11-22")
        self.assertEqual(len(self.read("actions", "2026-11-29")["healthActivities"]), 1)
        with self.assertRaises(ApiError):
            self.update(schedule, "2026-11-23", performedOn="2026-11-23", minutes=20)
        self.write(f"health-schedules/{schedule['id']}", {"endsOn": "2026-11-29"}, "PATCH")
        self.assertNotIn("healthActivities", self.read("actions", "2026-12-06"))
        self.update(schedule, "2026-11-22", performedOn="2026-11-23", minutes=18)
        self.assertEqual(self.read("health-records")["records"][0]["date"], "2026-11-23")

    def test_backup_restores_measurements_one_time_activity_and_history(self):
        self.write("health-records", {"kind": "sleep", "date": "2026-11-22", "value": 430})
        self.write("health-records", {"kind": "exercise", "date": "2026-11-20", "name": "游泳", "value": 40})
        schedule = self.schedule(days=0)
        self.update(schedule, "2026-11-22", performedOn="2026-11-22", minutes=25)
        expected = self.read("health-records")
        self.assertNotIn("healthActivities", self.read("actions", "2026-11-23"))
        archive = self.root / "health.lifeos"
        export_backup(self.path, archive)
        self.path = initialize_database(self.root / "restored")
        with verified_backup(archive) as (source, _):
            replace_records(self.path, source)
        self.assertEqual(self.read("health-records"), expected)

    def test_removing_occurrence_result_and_schedule_preserves_independent_history(self):
        weight = self.write("health-records", {"kind": "weight", "date": "2026-11-22", "value": 7030})
        schedule = self.schedule()
        day, moved, next_week = "2026-11-22", "2026-11-23", "2026-11-29"
        self.update(schedule, day, date=moved)
        self.update(schedule, day, performedOn=moved, minutes=20)
        with self.assertRaises(ApiError):
            self.update(schedule, day, operation="delete-occurrence")
        self.update(schedule, day, operation="delete-result")
        pending, = self.read("actions", moved)["healthActivities"]
        self.assertIsNone(pending["minutes"])
        self.assertEqual(self.read("health-records")["records"], [weight])

        self.update(schedule, day, operation="delete-occurrence")
        for date_value in (day, moved):
            self.assertNotIn("healthActivities", self.read("actions", date_value))
        self.assertEqual(len(self.read("actions", next_week)["healthActivities"]), 1)
        with self.assertRaises(ApiError):
            self.update(schedule, day, performedOn=moved, minutes=10)

        archive = self.root / "cancelled-health.lifeos"
        export_backup(self.path, archive)
        self.path = initialize_database(self.root / "restored")
        with verified_backup(archive) as (source, _):
            replace_records(self.path, source)
        self.assertNotIn("healthActivities", self.read("actions", day))

        self.update(schedule, next_week, performedOn=next_week, minutes=18)
        self.assertTrue(delete_health_record(self.path, "health-schedules", schedule["id"]))
        self.assertFalse(delete_health_record(self.path, "health-schedules", schedule["id"]))
        self.assertTrue(delete_health_record(self.path, "health-records", weight["id"]))
        remaining, = self.read("health-records")["records"]
        self.assertEqual((remaining["kind"], remaining["name"], remaining["value"]), ("exercise", "慢跑", 18))
        self.assertNotIn("scheduleId", remaining)
        self.assertNotIn("healthActivities", self.read("actions", next_week))

    def test_older_health_data_retains_completed_occurrence_after_upgrade_and_restore(self):
        directory = self.root / "previous-release"
        with patch("backend.database.MIGRATIONS", MIGRATIONS[:9]):
            older = initialize_database(directory)
        with closing(connect(older)) as connection, connection:
            connection.execute("""
                INSERT INTO health_schedules (id, name, starts_on, interval_days)
                VALUES (1, '慢跑', '2026-11-22', 7)
            """)
            connection.execute("""
                INSERT INTO health_occurrences (schedule_id, original_date, scheduled_date, performed_on, minutes)
                VALUES (1, '2026-11-22', '2026-11-22', '2026-11-22', 18)
            """)

        archive = self.root / "previous-health.lifeos"
        export_backup(older, archive)
        recovered = initialize_database(self.root / "restored")
        with verified_backup(archive) as (source, _):
            replace_records(recovered, source)

        for profile in (initialize_database(directory), recovered):
            with self.subTest(profile=profile.parent.name):
                self.path = profile
                original, = self.read("health-records")["activities"]
                self.assertEqual(original["minutes"], 18)
                record, = self.read("health-records")["records"]
                self.assertEqual(record["value"], 18)
                self.update({"id": 1}, "2026-11-22", operation="delete-result")
                self.assertEqual(self.read("health-records")["records"], [])
