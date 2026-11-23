from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.api_validation import ApiError
from backend.database import initialize_database
from backend.plan_api import read_resource, write_resource


class ActionLinkTests(unittest.TestCase):
    def setUp(self):
        self.path = initialize_database(Path(self.enterContext(TemporaryDirectory())))
        self.today = date(2026, 11, 22)

    def write(self, endpoint, payload, method="POST"):
        return write_resource(self.path, self.today, f"/api/{endpoint}", method, payload)

    def read(self, endpoint):
        return read_resource(self.path, self.today, f"/api/{endpoint}", "")

    def link(self, action, kind, source_id=None):
        values = {"kind": kind}
        if source_id is not None:
            values["sourceId"] = source_id
        return self.write(f"action-links/{action['id']}", values, "PATCH")

    def test_moves_existing_action_and_clears_old_source_in_one_write(self):
        project = self.write("career-projects", {"name": "项目"})
        contact = self.write("career-contacts", {"name": "联系人"})
        action = self.write("actions", {"title": "准备写提纲"})
        self.assertEqual(self.read("action-links")["actions"], [action])
        self.link(action, "project", project["id"])
        current = self.read("career")["projects"][0]
        self.assertEqual((current["actionId"], current["nextStep"]), (action["id"], action["title"]))
        self.assertEqual(self.read("action-links")["actions"], [])

        self.link(action, "contact", contact["id"])
        career = self.read("career")
        self.assertIsNone(career["projects"][0]["actionId"])
        self.assertEqual(career["contacts"][0]["actionId"], action["id"])

        self.link(action, "temporary")
        self.assertIsNone(self.read("career")["contacts"][0]["actionId"])
        self.assertEqual(self.read("actions")["actions"], [action])

    def test_preserves_current_pending_and_communication_links(self):
        contact = self.write("career-contacts", {"name": "审阅人", "nextDate": self.today.isoformat()})
        project = self.write("career-projects", {
            "name": "项目", "nextStep": "旧下一步", "actionDate": self.today.isoformat(),
        })
        existing = self.write("actions", {"title": "候选"})
        for source, kind in ((contact, "contact"), (project, "project")):
            with self.subTest(kind=kind), self.assertRaises(ApiError):
                self.link(existing, kind, source["id"])
        self.assertEqual(self.read(f"actions/{existing['id']}"), existing)
        self.write("career-communications", {
            "contactId": contact["id"], "actionId": contact["actionId"], "date": self.today.isoformat(),
            "notes": "已交流",
        })
        with self.assertRaises(ApiError):
            self.link({"id": contact["actionId"]}, "temporary")
        self.assertEqual(self.read("career")["communications"][0]["actionId"], contact["actionId"])

    def test_stale_source_selection_does_not_steal_action_or_change_title(self):
        contact = self.write("career-contacts", {"name": "同学"})
        project = self.write("career-projects", {"name": "项目"})
        action = self.write("actions", {"title": "确认报名"})
        self.link(action, "contact", contact["id"])
        self.write(f"career-contacts/{contact['id']}", {"name": "同事", "nextDate": "2026-11-23"}, "PATCH")
        current = self.read(f"actions/{action['id']}")
        self.assertEqual((current["title"], current["date"], current["contactId"]), ("确认报名", "2026-11-23", contact["id"]))
        with self.assertRaisesRegex(ApiError, "已有变化"):
            self.write(f"action-links/{action['id']}", {
                "kind": "project", "sourceId": project["id"], "expected": {"kind": "temporary"},
            }, "PATCH")
        self.assertEqual(self.read(f"actions/{action['id']}"), current)
