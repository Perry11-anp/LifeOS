import base64
from contextlib import closing
from datetime import date
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from backend.api_validation import ApiError
from backend.backup import DATABASE, MANIFEST
from backend.database import MIGRATIONS, connect, initialize_database
from backend.pages import page_request
from backend.plan_api import delete_resource, write_resource
from test_backup import request, start_profile


PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)
UPLOAD = {"name": "封面.png", "data": base64.b64encode(PNG).decode()}


def doc(*blocks):
    return {"type": "doc", "content": list(blocks)}


def paragraph(text, *marks):
    node = {"type": "text", "text": text}
    if marks:
        node["marks"] = list(marks)
    return {"type": "paragraph", "content": [node]}


def image(attachment):
    return {"type": "image", "attrs": {"src": f"/api/attachments/{attachment}", "alt": None, "title": None,
                                        "width": None, "height": None}}


class PageTests(unittest.TestCase):
    def setUp(self):
        self.path = initialize_database(Path(self.enterContext(TemporaryDirectory())))
        self.today = date(2026, 12, 18)

    def page(self, method, key="dreams", payload=None, query="", today=None):
        suffix = "/images" if method == "POST" else ""
        target = f"/api/pages/{key}{suffix}" if key else "/api/pages"
        return page_request(self.path, today or self.today, method, target, query, payload)[1]

    def dream(self, title="环球旅行"):
        return write_resource(self.path, self.today, "/api/dreams", "POST", {"title": title})["id"]

    def attachments(self):
        with closing(connect(self.path)) as connection:
            return {row[0] for row in connection.execute("SELECT id FROM attachments")}

    def test_module_and_record_pages_keep_icon_cover_and_body(self):
        self.assertEqual(self.page("GET"), {"key": "dreams", "icon": "", "coverId": None, "body": None})
        dream = self.dream()
        key = f"dreams:{dream}"
        cover = self.page("POST", key, UPLOAD)["id"]
        body = doc(
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "为什么"}]},
            paragraph("看看世界", {"type": "link", "attrs": {
                "href": "https://example.com", "target": "_blank", "rel": "noopener noreferrer nofollow",
                "class": None, "title": None,
            }}),
            {"type": "callout", "attrs": {"emoji": "💡", "color": "blue"}, "content": [paragraph("先存旅费")]},
            {"type": "taskList", "content": [
                {"type": "taskItem", "attrs": {"checked": True}, "content": [paragraph("办护照")]},
            ]},
            {"type": "details", "content": [
                {"type": "detailsSummary", "content": [{"type": "text", "text": "路线"}]},
                {"type": "detailsContent", "content": [paragraph("先去冰岛")]},
            ]},
        )
        saved = self.page("PATCH", key, {"icon": "🌍", "coverId": cover, "body": body})
        self.assertEqual(saved, {"key": key, "icon": "🌍", "coverId": cover, "body": body})
        self.assertEqual(self.page("GET", key), saved)
        self.assertEqual(self.page("GET", None, query="collection=dreams"), {str(dream): {"icon": "🌍", "coverId": cover}})
        self.assertEqual(self.page("PATCH", key, {"icon": ""})["icon"], "")
        for icon in ("ab", "🌍 ", "\n", "🌍" * 17, 7):
            with self.subTest(icon=icon), self.assertRaises(ApiError):
                self.page("PATCH", key, {"icon": icon})

    def test_unknown_keys_and_missing_records_are_not_found(self):
        for key in ("settings", "dreams:999", "actions:1", "dreams:0", "skills"):
            with self.subTest(key=key), self.assertRaises(ApiError) as raised:
                self.page("GET", key)
            self.assertEqual(raised.exception.status, 404)
        with self.assertRaises(ApiError):
            self.page("POST", "dreams:999", UPLOAD)
        with self.assertRaises(ApiError):
            self.page("GET", None, query="collection=settings")

    def test_body_accepts_only_known_nodes_marks_and_attributes(self):
        key = f"dreams:{self.dream()}"
        rejected = (
            {"type": "paragraph"},
            doc({"type": "script", "content": []}),
            doc({"type": "heading", "attrs": {"level": 1, "id": "x"}}),
            doc({"type": "heading", "attrs": {"level": 4}}),
            doc(paragraph("点我", {"type": "link", "attrs": {"href": "javascript:alert(1)"}})),
            doc(paragraph("颜色", {"type": "highlight"})),
            doc({"type": "paragraph", "content": [{"type": "text", "text": ""}]}),
            doc({"type": "paragraph", "text": "块里不能直接放文字"}),
            doc({"type": "image", "attrs": {"src": "https://example.com/a.png"}}),
            doc({"type": "callout", "attrs": {"color": "neon"}, "content": [paragraph("提示")]}),
            doc(*[paragraph("字" * 1000)] * 200),
        )
        for body in rejected:
            with self.subTest(body=json.dumps(body, ensure_ascii=False)[:80]), self.assertRaises(ApiError):
                self.page("PATCH", key, {"body": body})
        nested = paragraph("底")
        for _ in range(30):
            nested = {"type": "blockquote", "content": [nested]}
        with self.assertRaises(ApiError):
            self.page("PATCH", key, {"body": doc(nested)})
        self.assertIsNone(self.page("GET", key)["body"])

    def test_images_belong_to_their_page_and_leave_with_it(self):
        first, second = f"dreams:{self.dream()}", f"dreams:{self.dream('学吉他')}"
        mine = self.page("POST", first, UPLOAD)["id"]
        other = self.page("POST", second, UPLOAD)["id"]
        for change in ({"coverId": other}, {"body": doc(image(other))}, {"coverId": 999}):
            with self.subTest(change=change), self.assertRaises(ApiError):
                self.page("PATCH", first, change)
        self.page("PATCH", first, {"coverId": mine, "body": doc(paragraph("封面"))})
        replacement = self.page("POST", first, UPLOAD)["id"]
        self.page("PATCH", first, {"coverId": replacement})
        self.assertNotIn(mine, self.attachments())
        with self.assertRaises(ApiError):
            delete_resource(self.path, f"/api/attachments/{replacement}")

        delete_resource(self.path, f"/api/{first.replace(':', '/')}")
        self.assertEqual(self.attachments(), {other})
        with closing(connect(self.path)) as connection:
            self.assertEqual([row[0] for row in connection.execute("SELECT page_key FROM pages")], [second])

    def test_image_left_out_of_the_body_survives_undo_and_goes_after_the_grace_period(self):
        key = f"dreams:{self.dream()}"
        photo = self.page("POST", key, UPLOAD)["id"]
        self.page("PATCH", key, {"body": doc(image(photo))})
        self.page("PATCH", key, {"body": doc(paragraph("删掉图片"))}, today=date(2026, 12, 1))
        self.page("PATCH", key, {"body": doc(image(photo))}, today=date(2026, 12, 2))
        self.assertIn(photo, self.attachments())
        self.page("PATCH", key, {"body": None}, today=date(2026, 12, 3))
        self.page("PATCH", key, {"icon": "🎸"}, today=date(2027, 2, 1))
        self.assertIn(photo, self.attachments())
        self.page("PATCH", key, {"body": doc(paragraph("一个月后"))}, today=date(2027, 1, 2))
        self.assertIn(photo, self.attachments())
        self.page("PATCH", key, {"body": doc(paragraph("满一个月"))}, today=date(2027, 1, 3))
        self.assertNotIn(photo, self.attachments())
        with self.assertRaises(ApiError):
            self.page("PATCH", key, {"body": doc(image(photo))})

    def test_deleting_a_parent_record_removes_the_pages_of_records_deleted_with_it(self):
        direction = write_resource(self.path, self.today, "/api/learning-directions", "POST", {"name": "写作"})["id"]
        resource = write_resource(self.path, self.today, "/api/learning-resources", "POST", {
            "directionId": direction, "name": "写作课", "kind": "course", "status": "active",
        })["id"]
        key = f"learning-resources:{resource}"
        self.page("POST", key, UPLOAD)
        self.page("PATCH", key, {"icon": "✍️"})
        delete_resource(self.path, f"/api/learning-directions/{direction}")
        with closing(connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM pages").fetchone()[0], 0)
        self.assertEqual(self.attachments(), set())

    def test_existing_profile_upgrades_without_pages(self):
        data_dir = self.path.parent / "previous"
        with patch("backend.database.MIGRATIONS", MIGRATIONS[:10]):
            database = initialize_database(data_dir)
        with closing(connect(database)) as connection, connection:
            connection.execute("INSERT INTO dreams (id, title) VALUES (3, '旧理想')")
        initialize_database(data_dir)
        self.path = database
        self.assertEqual(self.page("GET", "dreams:3")["icon"], "")
        self.page("PATCH", "dreams:3", {"icon": "📜"})
        self.assertEqual(self.page("GET", None, query="collection=dreams"), {"3": {"icon": "📜", "coverId": None}})


class PageServerTests(unittest.TestCase):
    def setUp(self):
        self.server = start_profile(self, Path(self.enterContext(TemporaryDirectory())))

    def test_routes_views_and_backup_round_trip(self):
        status, dream = request(self.server, "POST", "/api/dreams", {"title": "写一本书"})
        key = f"dreams:{dream['id']}"
        status, uploaded = request(self.server, "POST", f"/api/pages/{key}/images", UPLOAD)
        self.assertEqual(status, 201)
        status, served = request(self.server, "GET", uploaded["src"])
        self.assertEqual((status, served), (200, PNG))
        self.assertEqual(request(self.server, "PATCH", f"/api/pages/{key}", {"coverId": uploaded["id"]},
                                 {"Origin": "http://example.invalid"})[0], 403)
        body = doc(paragraph("第一章"), image(uploaded["id"]))
        status, page = request(self.server, "PATCH", f"/api/pages/{key}", {"icon": "📖", "body": body})
        self.assertEqual((status, page["body"]), (200, body))
        self.assertEqual(request(self.server, "DELETE", f"/api/pages/{key}")[0], 404)
        self.assertEqual(request(self.server, "GET", "/api/pages/dreams:1/extra")[0], 404)

        view = {"type": "table", "sort": {"field": "targetDate", "descending": True}, "hidden": ["reason"]}
        status, settings = request(self.server, "PATCH", "/api/settings", {"views": {"dreams": view}})
        self.assertEqual(settings["views"], {"dreams": view})
        for views in ({"settings": view}, {"dreams": {"type": "calendar"}}, {"dreams": {**view, "hidden": ["a b"]}},
                      {"dreams": {**view, "sort": {"field": "title"}}}, {"dreams": {**view, "hidden": ["x", "x"]}}):
            with self.subTest(views=views):
                self.assertEqual(request(self.server, "PATCH", "/api/settings", {"views": views})[0], 400)
        self.assertEqual(request(self.server, "PATCH", "/api/settings", {"theme": "dark"})[0], 400)

        status, archive = request(self.server, "GET", "/api/backup")
        target = start_profile(self, Path(self.enterContext(TemporaryDirectory())))
        status, preview = request(target, "POST", "/api/backup/preview", archive)
        self.assertEqual(status, 200, preview)
        request(target, "POST", "/api/backup/restore", archive, {"X-LifeOS-Backup-Confirmation": preview["confirmation"]})
        self.assertEqual(request(target, "GET", f"/api/pages/{key}")[1], page)
        self.assertEqual(request(target, "GET", "/api/settings")[1]["views"], {"dreams": view})
        self.assertEqual(request(target, "GET", uploaded["src"])[1], PNG)

        status, settings = request(target, "POST", "/api/settings/reset", {"confirmation": "重置所有信息"})
        self.assertEqual(settings["views"], {})
        self.assertEqual(request(target, "GET", "/api/pages/dreams")[1]["icon"], "")

    def test_damaged_pages_and_settings_in_a_backup_are_refused(self):
        request(self.server, "POST", "/api/dreams", {"title": "写一本书"})
        request(self.server, "PATCH", "/api/pages/dreams:1", {"body": doc(paragraph("正文"))})
        status, archive = request(self.server, "GET", "/api/backup")
        damages = (
            "UPDATE pages SET body = '{\"type\":\"doc\",\"content\":[{\"type\":\"iframe\"}]}'",
            "UPDATE pages SET page_key = 'dreams:2'",
            "UPDATE pages SET icon = 'abc'",
            "INSERT INTO settings VALUES ('view:dreams', '{\"type\":\"calendar\"}')",
            "INSERT INTO settings VALUES ('theme', '\"dark\"')",
        )
        root = Path(self.enterContext(TemporaryDirectory()))
        for damage in damages:
            with self.subTest(damage=damage):
                (root / "original.lifeos").write_bytes(archive)
                with zipfile.ZipFile(root / "original.lifeos") as original:
                    metadata = json.loads(original.read(MANIFEST))
                    (root / DATABASE).write_bytes(original.read(DATABASE))
                with closing(connect(root / DATABASE)) as database, database:
                    database.execute(damage)
                metadata["databaseSha256"] = hashlib.sha256((root / DATABASE).read_bytes()).hexdigest()
                with zipfile.ZipFile(root / "damaged.lifeos", "w") as damaged:
                    damaged.writestr(MANIFEST, json.dumps(metadata))
                    damaged.write(root / DATABASE, DATABASE)
                status, response = request(self.server, "POST", "/api/backup/preview", (root / "damaged.lifeos").read_bytes())
                self.assertEqual(status, 400, response)


if __name__ == "__main__":
    unittest.main()
