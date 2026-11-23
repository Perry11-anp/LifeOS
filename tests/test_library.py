from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.api_validation import ApiError
from backend.database import connect, initialize_database
from backend.plan_api import read_resource, write_resource


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.path = initialize_database(Path(self.enterContext(TemporaryDirectory())))
        self.today = date(2026, 11, 22)

    def read(self, resource):
        return read_resource(self.path, self.today, f"/api/{resource}", "")

    def write(self, resource, values, record_id=None):
        endpoint = f"{resource}/{record_id}" if record_id else resource
        return write_resource(self.path, self.today, f"/api/{endpoint}", "PATCH" if record_id else "POST", values)

    def test_records_stay_independent_of_explicit_actions(self):
        direction = self.write("learning-directions", {"name": "写作"})
        resource = self.write("learning-resources", {
            "directionId": direction["id"], "name": "写作课", "status": "active", "kind": "course", "notes": "先列提纲",
        })
        hobby = self.write("hobbies", {"name": "旅行"})
        entry = self.write("hobby-entries", {
            "hobbyId": hobby["id"], "name": "步道", "kind": "activity", "date": "2026-11-22",
            "location": "西山", "rating": 9,
        })
        self.assertEqual(self.read("actions")["actions"], [])
        action = self.write("actions", {
            "title": "练习提纲", "kind": "learning", "resourceId": resource["id"], "date": "2026-11-22",
        })
        self.write("actions", {"completed": True}, action["id"])
        self.assertEqual(self.read("learning")["actions"], self.read("actions")["actions"])
        self.assertEqual(self.read("hobbies")["entries"], [entry])
        self.assertEqual(self.read("learning")["resources"][0]["notes"], "先列提纲")

    def test_moment_precision_and_completed_goal_link(self):
        goal = self.write("annual-goals", {"title": "完成第一篇作品", "year": 2026})
        values = {"title": goal["title"], "year": 2026, "goalId": goal["id"]}
        with self.assertRaises(ApiError):
            self.write("moments", values)
        self.write("annual-goals", {"completed": True}, goal["id"])
        moment = self.write("moments", values)
        with self.assertRaises(ApiError):
            self.write("moments", {"date": "2025-11-22"}, moment["id"])
        self.assertEqual(self.read("moments")["moments"], [moment])
        self.assertIsNone(moment["date"])
        self.assertEqual(moment["goalId"], goal["id"])

        self.write("annual-goals", {"completed": False}, goal["id"])
        corrected = self.write("moments", {"goalId": goal["id"], "significance": "保留旧关联"}, moment["id"])
        self.assertEqual(corrected["goalId"], goal["id"])
        self.assertIsNone(self.write("moments", {"goalId": None}, moment["id"])["goalId"])
        with self.assertRaises(ApiError):
            self.write("moments", {"goalId": goal["id"]}, moment["id"])
        other = self.write("annual-goals", {"title": "完成第二篇作品", "year": 2027, "completed": True})
        self.write("moments", {"goalId": other["id"]}, moment["id"])
        self.assertEqual(self.read("moments")["moments"], [{**corrected, "goalId": other["id"]}])

    def test_invalid_image_keeps_existing_entry(self):
        hobby = self.write("hobbies", {"name": "绘画"})
        values = {"hobbyId": hobby["id"], "name": "素描", "kind": "work", "date": "2026-11-22"}
        record = self.write("hobby-entries", values)
        with self.assertRaises(ApiError):
            self.write("hobby-entries", {"name": "错误标题", "image": {"name": "invalid.svg", "data": "PHN2Zz4="}}, record["id"])
        self.assertEqual(self.read("hobbies")["entries"], [record])
        with closing(connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM attachments").fetchone()[0], 0)
