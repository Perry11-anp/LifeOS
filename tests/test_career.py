from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.api_validation import ApiError
from backend.backup import export_backup, replace_records, verified_backup
from backend.career import delete_career_record
from backend.database import RecordValidationError, initialize_database
from backend.plan_api import read_resource, write_resource


class CareerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = initialize_database(self.root / "data")
        self.today = date(2026, 11, 22)

    def read(self, resource, query=""):
        return read_resource(self.path, self.today, f"/api/{resource}", query)

    def write(self, resource, payload, record_id=None):
        endpoint = f"{resource}/{record_id}" if record_id else resource
        return write_resource(self.path, self.today, f"/api/{endpoint}", "PATCH" if record_id else "POST", payload)

    def test_project_deadline_stays_on_board_and_action_is_shared(self):
        project = self.write("career-projects", {
            "name": "发布手册", "delivery": "第一版草稿", "deadline": "2026-11-22", "nextStep": "校对目录",
        })
        self.assertEqual(self.read("actions")["actions"], [])
        project = self.write("career-projects", {
            "status": "active", "actionDate": "2026-11-22",
        }, project["id"])
        action, = self.read("actions")["actions"]
        self.assertEqual(action["id"], project["actionId"])
        self.assertEqual(action["projectId"], project["id"])
        self.write("actions", {"date": "2026-11-23", "title": "校对第三章", "completed": True}, action["id"])
        by_source, = self.read("career")["projects"]
        self.assertEqual((by_source["nextStep"], by_source["actionDate"], by_source["actionCompleted"]),
                         ("校对第三章", "2026-11-23", True))
        self.assertEqual(by_source["deadline"], "2026-11-22")
        next_step = self.write("career-projects", {"nextStep": "提交审核", "actionDate": "2026-11-24"}, project["id"])
        self.assertNotEqual(next_step["actionId"], action["id"])
        self.assertTrue(self.read(f"actions/{action['id']}")["completed"])
        self.assertEqual(
            [(record["id"], record["projectId"], record["completed"]) for record in self.read("career")["actions"]],
            [(action["id"], project["id"], True), (next_step["actionId"], project["id"], False)],
        )
        unscheduled = self.write("career-projects", {"actionDate": None}, project["id"])
        self.assertIsNone(unscheduled["actionId"])
        self.assertEqual(unscheduled["nextStep"], "提交审核")
        self.assertEqual(self.read("actions", "date=2026-11-24")["actions"], [])
        self.assertEqual([record["id"] for record in self.read("career")["actions"]], [action["id"]])

    def test_followup_is_named_in_the_language_of_the_page(self):
        def titles():
            return [action["title"] for action in self.read("career")["actions"]]

        contact = self.write("career-contacts", {"name": "Tian", "nextDate": "2026-11-22", "language": "en"})
        self.assertEqual(titles(), ["Contact Tian"])
        self.write("career-contacts", {"nextDate": "2026-11-23", "language": "zh-CN"}, contact["id"])
        self.assertEqual(titles(), ["Contact Tian"])
        self.write("career-contacts", {"name": "田老师", "language": "zh-CN"}, contact["id"])
        self.assertEqual(titles(), ["联系田老师"])

        # A to-do of the user's own that was linked to the contact keeps its title.
        other = self.write("career-contacts", {"name": "李编辑"})
        action = self.write("actions", {"title": "请李编辑看样书"})
        self.write("action-links", {"sourceId": other["id"], "kind": "contact"}, action["id"])
        self.write("career-contacts", {"name": "李主编", "language": "en"}, other["id"])
        self.assertIn("请李编辑看样书", titles())
        with self.assertRaises(ApiError):
            self.write("career-contacts", {"name": "田野", "language": "fr"}, contact["id"])

    def test_followup_uses_one_action_and_preserves_communication_on_correction(self):
        contact = self.write("career-contacts", {
            "name": "周宁", "background": "读书会认识", "frequency": 14, "nextDate": "2026-11-22",
        })
        self.write("career-communications", {"contactId": contact["id"], "date": "2026-11-18", "notes": "约好看初稿"})
        action, = self.read("actions")["actions"]
        self.assertEqual((action["title"], action["contactId"]), ("联系周宁", contact["id"]))
        communication = {
            "contactId": contact["id"], "date": "2026-11-22", "notes": "对方已收到",
            "actionId": action["id"], "nextDate": "2026-12-06",
        }
        record = self.write("career-communications", communication)
        self.assertTrue(self.read(f"actions/{action['id']}")["completed"])
        with self.assertRaises(ApiError):
            self.write("career-communications", communication)
        with self.assertRaises(RecordValidationError):
            self.write("actions", {"completed": False}, action["id"])
        other_contact = self.write("career-contacts", {"name": "另一位联系人"})
        with self.assertRaises(ApiError):
            self.write("career-communications", {"contactId": other_contact["id"]}, record["id"])
        self.write("career-communications", {"notes": "对方已读完"}, record["id"])
        later, = self.read("actions", "date=2026-12-06")["actions"]
        self.assertFalse(later["completed"])
        self.assertEqual((later["id"], later["contactId"]), (record["followUpId"], contact["id"]))
        self.assertEqual(
            [(record["id"], record["contactId"], record["completed"]) for record in self.read("career")["actions"]],
            [(action["id"], contact["id"], True), (later["id"], contact["id"], False)],
        )
        self.assertEqual([item["notes"] for item in self.read("career")["communications"]], ["对方已读完", "约好看初稿"])
        self.assertEqual(self.read("career")["communications"][0]["contactId"], contact["id"])

    def test_backup_roundtrip_and_invalid_scheduled_step(self):
        with self.assertRaises(ApiError):
            self.write("career-projects", {"name": "半成品", "actionDate": "2026-11-22"})
        self.assertEqual(self.read("career")["projects"], [])
        project = self.write("career-projects", {"name": "手册", "nextStep": "排版", "actionDate": "2026-11-22"})
        todo = self.write("career-todos", {"projectId": project["id"], "title": "准备模板"})
        self.write("career-todos", {"completed": True}, todo["id"])
        self.assertEqual(self.read("career")["todos"], [{**todo, "completed": True}])
        with self.assertRaises(RecordValidationError):
            self.write("career-todos", {"projectId": project["id"] + 1, "title": "无效项目"})
        contact = self.write("career-contacts", {"name": "编辑", "nextDate": "2026-11-22"})
        self.write("career-communications", {
            "contactId": contact["id"], "actionId": contact["actionId"],
            "notes": "核对目录", "date": "2026-11-22",
        })
        expected = self.read("career"), self.read("actions")
        archive = self.root / "career.lifeos"
        export_backup(self.path, archive)
        self.path = initialize_database(self.root / "restored")
        with verified_backup(archive) as (source, _):
            replace_records(self.path, source)
        self.assertEqual((self.read("career"), self.read("actions")), expected)

    def test_removing_career_records_keeps_daily_actions_as_temporary(self):
        project = self.write("career-projects", {"name": "手册", "nextStep": "排版", "actionDate": self.today.isoformat()})
        self.write("career-todos", {"projectId": project["id"], "title": "准备模板"})
        contact = self.write("career-contacts", {"name": "编辑", "nextDate": self.today.isoformat()})
        self.write("career-communications", {
            "contactId": contact["id"], "actionId": contact["actionId"], "notes": "核对目录", "date": self.today.isoformat(),
        })

        self.assertTrue(delete_career_record(self.path, "career-projects", project["id"]))
        self.assertTrue(delete_career_record(self.path, "career-contacts", contact["id"]))
        self.assertFalse(delete_career_record(self.path, "career-contacts", contact["id"]))
        for collection in ("projects", "todos", "actions", "contacts", "communications"):
            self.assertEqual(self.read("career")[collection], [])
        for owner, completed in ((project, False), (contact, True)):
            action = self.read(f"actions/{owner['actionId']}")
            self.assertNotIn("kind", action)
            self.assertEqual(action["completed"], completed)
