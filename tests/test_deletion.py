from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.api_validation import ApiError
from backend.backup import export_backup, verified_backup
from backend.database import initialize_database
from backend.plan_api import delete_resource, read_resource, write_resource


class PlanningDeletionTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = initialize_database(self.root / "profile")
        self.today = date(2026, 11, 22)

    def create(self, resource, **fields):
        return write_resource(self.path, self.today, f"/api/{resource}", "POST", fields)

    def read(self, resource):
        return read_resource(self.path, self.today, f"/api/{resource}", "")

    def delete(self, resource, record_id):
        return delete_resource(self.path, f"/api/{resource}/{record_id}")

    def test_removing_planning_parents_preserves_independent_records_and_backup(self):
        dream = self.create("dreams", title="演奏")
        annual = self.create("annual-goals", title="首次演出", year=2026, dreamId=dream["id"], completed=True)
        moment = self.create("moments", title="登台", year=2026, goalId=annual["id"])
        month = self.create("month-goals", title="练曲子", month="2026-11", annualGoalId=annual["id"])
        plan = self.create("actions", title="找曲谱", kind="plan", monthGoalId=month["id"])
        skill = self.create("skills", name="钢琴")
        practice = self.create("actions", title="分手练", kind="practice", skillId=skill["id"], monthGoalId=month["id"])

        self.assertEqual(self.delete("dreams", dream["id"]), {"deleted": True})
        self.assertIsNone(self.read("planning")["annualGoals"][0]["dreamId"])
        self.delete("annual-goals", annual["id"])
        self.assertEqual(self.read("planning")["monthGoals"], [])
        self.assertIsNone(self.read("moments")["moments"][0]["goalId"])
        self.assertNotIn("kind", self.read(f"actions/{plan['id']}"))
        self.assertIsNone(self.read(f"actions/{practice['id']}")["monthGoalId"])
        self.delete("skills", skill["id"])
        self.assertEqual(self.read("practice")["actions"], [])
        self.assertEqual(self.read("moments")["moments"][0]["id"], moment["id"])
        archive = self.root / "after-deletion.lifeos"
        export_backup(self.path, archive)
        with verified_backup(archive):
            pass

    def test_deleting_linked_action_preserves_project_description_and_communication(self):
        project = self.create("career-projects", name="发布", nextStep="复核", actionDate=self.today.isoformat())
        contact = self.create("career-contacts", name="周宁", nextDate=self.today.isoformat())
        communication = self.create(
            "career-communications", contactId=contact["id"], actionId=contact["actionId"],
            date=self.today.isoformat(), notes="已告知",
        )
        self.delete("actions", project["actionId"])
        self.delete("actions", contact["actionId"])
        career = self.read("career")
        self.assertEqual((career["projects"][0]["actionId"], career["projects"][0]["nextStep"]), (None, "复核"))
        self.assertEqual(career["communications"], [{**communication, "actionId": None}])
        with self.assertRaises(ApiError):
            self.delete("actions", contact["actionId"])
