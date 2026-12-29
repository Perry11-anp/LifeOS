from contextlib import closing
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
import zipfile

from backend.backup import DATABASE, MANIFEST, export_backup, schema
from backend.database import MIGRATIONS, connect, initialize_database
from backend.server import create_server
from backend.settings import SUMMARY_MODULES


IMAGE = bytes.fromhex("47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b")


def start_profile(test, directory):
    server = create_server("127.0.0.1", 0, data_dir=directory, static_dir=directory)
    worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    worker.start()
    test.addCleanup(server.server_close)
    test.addCleanup(worker.join, 5)
    test.addCleanup(server.shutdown)
    return server


def request(server, method, path, data=None, headers=None):
    headers = dict(headers or {})
    if isinstance(data, dict):
        data = json.dumps(data)
        headers["Content-Type"] = "application/json"
    elif isinstance(data, bytes):
        headers["Content-Type"] = "application/octet-stream"
    with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=10)) as client:
        client.request(method, path, data, headers)
        with client.getresponse() as response:
            body = response.read()
            if response.getheader("Content-Type", "").startswith("application/json"):
                body = json.loads(body)
            return response.status, body


def seed_records(path):
    with closing(connect(path)) as database, database:
        database.execute("INSERT INTO dreams(id,title) VALUES (10,'音乐理想')")
        database.execute("INSERT INTO annual_goals(id,year,dream_id,title) VALUES (11,2026,10,'弹熟三首曲子')")
        database.execute("INSERT INTO month_goals(id,annual_goal_id,month,title) VALUES (12,11,'2026-11','第一首')")
        database.execute("INSERT INTO skills(id,name) VALUES (13,'钢琴')")
        database.execute("""
            INSERT INTO actions(id,title,scheduled_date,kind,month_goal_id,skill_id,completed)
            VALUES (14,'慢练','2026-11-22','practice',12,13,1)
        """)
        database.execute("INSERT INTO practice_results(action_id,minutes,practiced_on) VALUES (14,25,'2026-11-22')")
        database.execute("INSERT INTO settings VALUES ('homeSummaries','[\"practice\"]')")
        database.execute("INSERT INTO attachments VALUES (15,'测试图.gif','image/gif',?,?)", (
            IMAGE, hashlib.sha256(IMAGE).hexdigest(),
        ))
        database.execute("INSERT INTO journal_entries(id,occurred_on,feeling,other) VALUES (16,'2026-11-22','平静','心事')")


class BackupTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.source = start_profile(self, self.root / "source")
        self.target = start_profile(self, self.root / "target")
        seed_records(self.source.database_path)

    def export(self, profile):
        status, data = request(profile, "GET", "/api/backup")
        self.assertEqual(status, 200, data)
        return data

    def preview(self, data):
        status, metadata = request(self.target, "POST", "/api/backup/preview", data)
        self.assertEqual(status, 200, metadata)
        return metadata["confirmation"]

    def restore(self, data, token):
        return request(self.target, "POST", "/api/backup/restore", data, {"X-LifeOS-Backup-Confirmation": token})

    def rewrite(self, data, metadata_update=None, update_database=None):
        archive_path = self.root / "original.lifeos"
        archive_path.write_bytes(data)
        with zipfile.ZipFile(archive_path) as original:
            metadata = json.loads(original.read(MANIFEST))
            database_path = self.root / "edited.db"
            database_path.write_bytes(original.read(DATABASE))
        if update_database:
            with closing(connect(database_path)) as database, database:
                update_database(database)
            metadata["databaseSha256"] = hashlib.sha256(database_path.read_bytes()).hexdigest()
        metadata.update(metadata_update or {})
        with zipfile.ZipFile(archive_path, "w") as modified:
            modified.writestr(MANIFEST, json.dumps(metadata))
            modified.write(database_path, DATABASE)
        return archive_path.read_bytes()

    def test_restores_empty_and_existing_profiles_with_identical_attachment_and_links(self):
        data = self.export(self.source)
        for restore_count in range(2):
            with self.subTest(restore_count=restore_count):
                if restore_count:
                    request(self.target, "POST", "/api/actions", {"title": "被替换的事项"})
                    request(self.target, "PATCH", "/api/settings", {"homeSummaries": []})
                self.assertEqual(self.restore(data, self.preview(data))[0], 200)
                self.assertEqual(request(self.target, "GET", "/api/settings")[1], {"homeSummaries": ["practice"], "views": {}})
                self.assertEqual(request(self.target, "GET", "/api/practice")[1]["actions"][0]["result"]["minutes"], 25)
                planning = request(self.target, "GET", "/api/planning?year=2026")[1]
                self.assertEqual((planning["annualGoals"][0]["dreamId"], planning["monthGoals"][0]["annualGoalId"],
                                  planning["actions"][0]["monthGoalId"]), (10, 11, 12))
                (entry,) = request(self.target, "GET", "/api/journal")[1]["entries"]
                self.assertEqual((entry["id"], entry["date"], entry["feeling"], entry["other"]), (16, "2026-11-22", "平静", "心事"))
                with closing(connect(self.target.database_path)) as database:
                    self.assertEqual(database.execute("SELECT content FROM attachments").fetchone()[0], IMAGE)
                    self.assertEqual(database.execute("SELECT COUNT(*) FROM actions").fetchone()[0], 1)
        self.assertEqual(request(self.target, "POST", "/api/actions", {"title": "恢复后新增"})[0], 201)

    def test_bad_files_and_unconfirmed_restore_keep_existing_data(self):
        seed_records(self.target.database_path)
        original = self.export(self.source)

        def damage_foreign_key(database):
            database.execute("PRAGMA foreign_keys=OFF")
            database.execute("UPDATE month_goals SET annual_goal_id = 999")

        files = {
            "损坏": b"not a backup",
            "格式版本": self.rewrite(original, {"formatVersion": 99}),
            "数据库版本": self.rewrite(original, {"databaseVersion": 99}),
            "校验值": self.rewrite(original, {"databaseSha256": "0" * 64}),
            "关联": self.rewrite(original, update_database=damage_foreign_key),
            "附件损坏": self.rewrite(original, update_database=lambda db: db.execute("UPDATE attachments SET content = x'01'")),
            "数据库结构": self.rewrite(original, update_database=lambda db: db.execute("CREATE TABLE unexpected(id)")),
        }
        for message, data in files.items():
            with self.subTest(message=message):
                status, body = request(self.target, "POST", "/api/backup/preview", data)
                self.assertEqual(status, 400)
                self.assertIn(message, body["error"])
        self.assertEqual(self.restore(original, "")[0], 400)
        self.assertEqual(self.restore(files["格式版本"], self.preview(original))[0], 400)
        self.assertEqual(request(self.target, "GET", "/api/settings")[1], {"homeSummaries": ["practice"], "views": {}})
        with closing(connect(self.target.database_path)) as database:
            self.assertEqual(database.execute("SELECT content FROM attachments").fetchone()[0], IMAGE)

    def test_failed_restore_rolls_back_deletes_and_inserted_records(self):
        seed_records(self.target.database_path)
        with closing(connect(self.target.database_path)) as target, target:
            target.execute("UPDATE actions SET title = '原事项'")
            target.execute("UPDATE practice_results SET minutes = 80")
            target.execute("""
                CREATE TRIGGER fail_restore BEFORE INSERT ON settings
                BEGIN SELECT RAISE(ABORT, 'test restore failure'); END;
            """)
        data = self.export(self.source)
        token = self.preview(data)
        status, error = self.restore(data, token)
        self.assertEqual(status, 400)
        self.assertIn("原有资料已保留", error["error"])
        with closing(connect(self.target.database_path)) as target, target:
            self.assertEqual(tuple(target.execute("SELECT title,completed FROM actions").fetchone()), ("原事项", 1))
            self.assertEqual(target.execute("SELECT minutes FROM practice_results").fetchone()[0], 80)
            self.assertEqual(target.execute("SELECT content FROM attachments").fetchone()[0], IMAGE)
            self.assertEqual(target.execute("SELECT value FROM settings").fetchone()[0], '["practice"]')
            target.execute("DROP TRIGGER fail_restore")
        self.assertEqual(self.restore(data, token)[0], 200)

    def test_restores_compatible_earlier_snapshot(self):
        for version in (2, 11):
            with self.subTest(version=version):
                with patch("backend.database.MIGRATIONS", MIGRATIONS[:version]):
                    previous = initialize_database(self.root / f"previous-{version}")
                with closing(connect(previous)) as source, source:
                    source.execute("INSERT INTO actions(title,scheduled_date) VALUES (?,'2026-11-22')", (f"旧资料 {version}",))
                export_dir = self.root / f"earlier-{version}"
                export_dir.mkdir()
                archive = export_dir / "earlier.lifeos"
                export_backup(previous, archive)
                data = archive.read_bytes()
                self.assertEqual(self.restore(data, self.preview(data))[0], 200)
                (action,) = request(self.target, "GET", "/api/actions?date=2026-11-22")[1]["actions"]
                self.assertEqual(action["title"], f"旧资料 {version}")
                self.assertEqual(request(self.target, "GET", "/api/settings")[0], 200)
                self.assertEqual(request(self.target, "GET", "/api/journal")[1]["entries"], [])

    def test_reset_requires_confirmation_and_exported_backup_can_restore_all_records(self):
        endpoint = "/api/settings/reset"
        snapshot = self.export(self.source)
        for fields in ({}, {"confirmation": "重置"}, {"confirmation": "重置所有信息", "extra": True}):
            with self.subTest(fields=fields):
                self.assertEqual(request(self.source, "POST", endpoint, fields)[0], 400)
        confirmation = {"confirmation": "重置所有信息"}
        self.assertEqual(request(self.source, "POST", endpoint, confirmation, {"Origin": "http://example.invalid"})[0], 403)
        self.assertEqual(request(self.source, "GET", "/api/settings")[1], {"homeSummaries": ["practice"], "views": {}})

        status, settings = request(self.source, "POST", endpoint, confirmation)
        self.assertEqual((status, settings), (200, {"homeSummaries": list(SUMMARY_MODULES), "views": {}}))
        with closing(connect(self.source.database_path)) as database:
            self.assertEqual(database.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            for kind, table, _, _ in schema(database):
                if kind == "table":
                    self.assertEqual(database.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0], 0, table)
        self.assertEqual(request(self.source, "POST", "/api/actions", {"title": "重新开始"})[0], 201)
        status, preview = request(self.source, "POST", "/api/backup/preview", snapshot)
        self.assertEqual(status, 200)
        status, _ = request(
            self.source, "POST", "/api/backup/restore", snapshot,
            {"X-LifeOS-Backup-Confirmation": preview["confirmation"]},
        )
        self.assertEqual(status, 200)
        self.assertEqual(request(self.source, "GET", "/api/settings")[1], {"homeSummaries": ["practice"], "views": {}})
        with closing(connect(self.source.database_path)) as database:
            self.assertEqual(database.execute("SELECT content FROM attachments").fetchone()[0], IMAGE)
            self.assertEqual(database.execute("SELECT minutes FROM practice_results").fetchone()[0], 25)

    def test_failed_reset_rolls_back_deleted_rows(self):
        with closing(connect(self.source.database_path)) as database, database:
            database.execute("""
                CREATE TRIGGER fail_reset BEFORE DELETE ON settings
                BEGIN SELECT RAISE(ABORT, 'test reset failure'); END;
            """)
        with self.assertLogs("backend.server", level="ERROR"):
            status, response = request(
                self.source, "POST", "/api/settings/reset", {"confirmation": "重置所有信息"},
            )
        self.assertEqual(status, 500)
        self.assertIn("原有资料已保留", response["error"])
        with closing(connect(self.source.database_path)) as database:
            self.assertEqual(database.execute("SELECT title FROM actions").fetchone()[0], "慢练")
            self.assertEqual(database.execute("SELECT content FROM attachments").fetchone()[0], IMAGE)
