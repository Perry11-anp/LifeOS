from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.api_validation import ApiError
from backend.database import connect, initialize_database
from backend.library import delete_library_record, read_attachment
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

    def test_journal_keeps_one_entry_a_day(self):
        self.assertEqual(self.read("journal"), {"today": "2026-11-22", "entries": []})
        first = self.write("journal-entries", {"date": "2026-11-22", "feeling": " 平静 ", "wins": "跑步\n读完一章"})
        self.assertEqual(first, {
            "id": first["id"], "date": "2026-11-22", "feeling": "平静", "wins": "跑步\n读完一章",
            "event": "", "emotion": "", "need": "", "hope": "", "other": "",
        })
        earlier = self.write("journal-entries", {"date": "2026-10-31", "other": "只写了心事"})
        with self.assertRaisesRegex(ApiError, "这一天已经写过日记"):
            self.write("journal-entries", {"date": "2026-11-22", "feeling": "重复"})
        with self.assertRaisesRegex(ApiError, "这一天已经写过日记"):
            self.write("journal-entries", {"date": "2026-11-22"}, earlier["id"])
        self.assertEqual(self.read("journal")["entries"], [first, earlier])

        added = self.write("journal-entries", {"date": "2026-11-22", "hope": "早点睡"}, first["id"])
        self.assertEqual(added, {**first, "hope": "早点睡"})
        moved = self.write("journal-entries", {"date": "2026-11-01"}, earlier["id"])
        self.assertEqual(self.read("journal")["entries"], [added, moved])
        self.assertTrue(delete_library_record(self.path, "journal-entries", first["id"]))
        self.assertEqual(self.read("journal")["entries"], [moved])

    def test_journal_entry_needs_a_day_and_something_written(self):
        for values in ({"feeling": "平静"}, {"date": "2026-11-22"}, {"date": "2026-11-22", "wins": " \n "},
                       {"date": "2026-02-30", "wins": "跑步"}, {"date": "2026-11-22", "feeling": "字" * 201}):
            with self.subTest(values=values), self.assertRaises(ApiError):
                self.write("journal-entries", values)
        entry = self.write("journal-entries", {"date": "2026-11-22", "feeling": "平静"})
        with self.assertRaisesRegex(ApiError, "请至少写一项"):
            self.write("journal-entries", {"feeling": ""}, entry["id"])
        self.assertEqual(self.read("journal")["entries"], [entry])

    def test_journal_summary_tells_only_whether_and_how_often(self):
        self.assertEqual(self.read("journal-summary"), {"today": "2026-11-22", "written": False, "monthCount": 0})
        for day in ("2025-11-22", "2026-10-31", "2026-11-01", "2026-11-21"):
            self.write("journal-entries", {"date": day, "other": "不外露的内容"})
        self.assertEqual(self.read("journal-summary"), {"today": "2026-11-22", "written": False, "monthCount": 2})
        self.write("journal-entries", {"date": "2026-11-22", "feeling": "平静"})
        self.assertEqual(self.read("journal-summary"), {"today": "2026-11-22", "written": True, "monthCount": 3})

    def test_invalid_image_keeps_existing_entry(self):
        hobby = self.write("hobbies", {"name": "绘画"})
        values = {"hobbyId": hobby["id"], "name": "素描", "kind": "work", "date": "2026-11-22"}
        record = self.write("hobby-entries", values)
        with self.assertRaises(ApiError):
            self.write("hobby-entries", {"name": "错误标题", "image": {"name": "invalid.svg", "data": "PHN2Zz4="}}, record["id"])
        self.assertEqual(self.read("hobbies")["entries"], [record])
        with closing(connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM attachments").fetchone()[0], 0)

    def test_removing_sources_unlinks_actions_and_cleans_owned_attachments(self):
        direction = self.write("learning-directions", {"name": "写作"})
        resource = self.write("learning-resources", {
            "directionId": direction["id"], "name": "写作课", "status": "active", "kind": "course",
        })
        hobby = self.write("hobbies", {"name": "绘画"})
        image = {"name": "作品.png", "data": "iVBORw0KGgo="}
        work = {"hobbyId": hobby["id"], "kind": "work", "date": self.today.isoformat(), "image": image}
        first, second, third = [self.write("hobby-entries", {**work, "name": name}) for name in ("素描", "水彩", "速写")]
        for kind, field, owner in (("learning", "resourceId", resource), ("hobby", "hobbyId", hobby)):
            self.write("actions", {"kind": kind, field: owner["id"], "title": kind, "date": self.today.isoformat()})

        self.assertTrue(delete_library_record(self.path, "attachments", first["attachmentId"]))
        self.assertIsNone(read_attachment(self.path, first["attachmentId"]))
        self.assertIn({**first, "attachmentId": None}, self.read("hobbies")["entries"])
        self.assertTrue(delete_library_record(self.path, "hobby-entries", second["id"]))
        self.assertIsNone(read_attachment(self.path, second["attachmentId"]))
        self.assertTrue(delete_library_record(self.path, "hobbies", hobby["id"]))
        self.assertIsNone(read_attachment(self.path, third["attachmentId"]))
        self.assertEqual(self.read("hobbies")["entries"], [])
        self.assertTrue(delete_library_record(self.path, "learning-directions", direction["id"]))
        self.assertEqual(self.read("learning")["resources"], [])
        self.assertEqual([action["title"] for action in self.read("actions")["actions"]], ["learning", "hobby"])
        self.assertTrue(all("kind" not in action for action in self.read("actions")["actions"]))
        with closing(connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM attachments").fetchone()[0], 0)
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])
