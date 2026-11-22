from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import date
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
import unittest

from backend.database import ACTION_TITLE_LIMIT, connect
from backend.server import create_server


class LocalServerTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        self.data_dir = directory / "data"
        self.static_dir = directory / "site"
        self.static_dir.mkdir()
        (self.static_dir / "index.html").write_text("<title>LifeOS</title>", encoding="utf-8")
        (self.static_dir / "main.js").write_text("export {};", encoding="utf-8")
        self.today = date(2026, 11, 22)

    @contextmanager
    def run_server(self, port=0):
        with create_server(
            "127.0.0.1", port, data_dir=self.data_dir, static_dir=self.static_dir, today=lambda: self.today
        ) as server:
            worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
            worker.start()
            self.server = server
            try:
                yield server
            finally:
                server.shutdown()
                worker.join()

    def request(self, method, path, body=None, headers=None):
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)) as connection:
            connection.request(method, path, body=body, headers=headers or {})
            with connection.getresponse() as response:
                return response.status, response.headers, response.read()

    def request_json(self, method, path, data=None):
        payload = json.dumps(data) if data is not None else None
        status, headers, body = self.request(method, path, payload, {"Content-Type": "application/json"})
        self.assertEqual(headers["Content-Type"], "application/json; charset=utf-8")
        return status, json.loads(body)

    def test_serves_local_interface_and_checks_correct_profile(self):
        with self.run_server():
            status, headers, body = self.request("GET", "/")
            self.assertEqual((status, body), (200, b"<title>LifeOS</title>"))
            self.assertEqual(headers["Cache-Control"], "no-store")
            status, headers, body = self.request("GET", "/main.js")
            self.assertEqual((status, body), (200, b"export {};"))
            self.assertEqual(headers["Content-Type"], "text/javascript; charset=utf-8")
            status, _, body = self.request("HEAD", "/")
            self.assertEqual((status, body), (200, b""))
            self.assertEqual(self.request("GET", "/missing.css")[0], 404)
            self.assertEqual(
                self.request_json("GET", "/api/health"),
                (200, {"app": "LifeOS", "dataDirectory": str(self.data_dir.resolve())}),
            )

    def test_actions_follow_the_current_date_and_survive_restart(self):
        day_actions = "/api/actions"
        with self.run_server() as server:
            port = server.server_port
            self.assertEqual(self.request_json("GET", day_actions), (200, {"date": "2026-11-22", "actions": []}))
            status, created = self.request_json("POST", day_actions, {"title": " 取快递 "})
            self.assertEqual(status, 201)
            self.assertEqual(created, {"id": created["id"], "title": "取快递", "date": "2026-11-22", "completed": False})
            action_path = f"{day_actions}/{created['id']}"
            completed = dict(created, completed=True)
            self.assertEqual(self.request_json("PATCH", action_path, {"completed": True}), (200, completed))

            self.today = date(2026, 11, 23)
            self.assertEqual(self.request_json("GET", day_actions), (200, {"date": "2026-11-23", "actions": []}))
            status, next_day = self.request_json("POST", day_actions, {"title": "收邮件"})
            self.assertEqual((status, next_day["date"]), (201, "2026-11-23"))
            with self.assertRaises(OSError):
                create_server("127.0.0.1", port, data_dir=self.data_dir, static_dir=self.static_dir).server_close()

        with self.run_server(port):
            yesterday = day_actions + "?date=2026-11-22"
            self.assertEqual(self.request_json("GET", yesterday), (200, {"date": "2026-11-22", "actions": [completed]}))
            corrected = dict(completed, title="去驿站取快递", completed=False)
            self.assertEqual(
                self.request_json("PATCH", action_path, {"title": corrected["title"], "completed": False}),
                (200, corrected),
            )
            self.assertEqual(self.request_json("GET", yesterday)[1]["actions"], [corrected])
            self.assertEqual(self.request_json("GET", day_actions)[1]["actions"], [next_day])

    def test_invalid_requests_leave_existing_rows_unchanged(self):
        with self.run_server():
            _, created = self.request_json("POST", "/api/actions", {"title": "取快递"})
            action_path = f"/api/actions/{created['id']}"
            for title in (" ", "\ud800", "二\n行", "\x00", "字" * (ACTION_TITLE_LIMIT + 1), 2):
                with self.subTest(title=title):
                    self.assertEqual(self.request_json("POST", "/api/actions", {"title": title})[0], 400)
            self.assertEqual(self.request_json("PATCH", action_path, {"completed": 1})[0], 400)
            self.assertEqual(self.request_json("PATCH", action_path, {})[0], 400)
            self.assertEqual(self.request_json("PATCH", "/api/actions/999", {"completed": False})[0], 404)
            self.assertEqual(self.request_json("GET", "/api/actions?date=2026-02-29")[0], 400)
            self.assertEqual(self.request_json("GET", "/api/actions?date=2026-11-22&date=2026-11-23")[0], 400)
            self.assertEqual(self.request_json("GET", "/api/actions")[1]["actions"], [created])

    def test_commit_failure_rolls_back_change_and_allows_retry(self):
        with self.run_server():
            _, created = self.request_json("POST", "/api/actions", {"title": "取快递"})
            action_path = f"/api/actions/{created['id']}"
            with closing(connect(self.server.database_path)) as database, database:
                database.execute("""
                    CREATE TABLE dependent_actions (
                        action_id INTEGER REFERENCES actions(id) DEFERRABLE INITIALLY DEFERRED
                    )
                """)
                database.execute("""
                    CREATE TRIGGER rejected_update AFTER UPDATE ON actions
                    BEGIN INSERT INTO dependent_actions (action_id) VALUES (-1); END
                """)

            correction = {"title": "去驿站取快递", "completed": True}
            with self.assertLogs("backend.server", level="ERROR"):
                self.assertEqual(self.request_json("PATCH", action_path, correction), (500, {"error": "保存失败，请重试。"}))
            self.assertEqual(self.request_json("GET", "/api/actions")[1]["actions"], [created])

            with closing(connect(self.server.database_path)) as database, database:
                database.execute("DROP TRIGGER rejected_update")
            corrected = dict(created, **correction)
            self.assertEqual(self.request_json("PATCH", action_path, correction), (200, corrected))
            self.assertEqual(self.request_json("GET", "/api/actions")[1]["actions"], [corrected])

    def test_simultaneous_changes_to_different_fields_are_preserved(self):
        with self.run_server():
            _, created = self.request_json("POST", "/api/actions", {"title": "取快递"})
            action_path = f"/api/actions/{created['id']}"
            start = Barrier(2, timeout=5)

            def update(change):
                start.wait()
                return self.request_json("PATCH", action_path, change)[0]

            with ThreadPoolExecutor(2) as workers:
                statuses = list(workers.map(update, [{"title": "去驿站取快递"}, {"completed": True}]))

            self.assertEqual(statuses, [200, 200])
            self.assertEqual(
                self.request_json("GET", "/api/actions")[1]["actions"],
                [dict(created, title="去驿站取快递", completed=True)],
            )

    def test_accepts_writes_only_from_local_interface_or_trusted_local_client(self):
        with self.run_server():
            payload = json.dumps({"title": "取快递"})
            self.assertEqual(self.request("GET", "/api/actions", headers={"Host": "other.example"})[0], 403)
            self.assertEqual(self.request("POST", "/api/actions", payload, {"Content-Type": "text/plain"})[0], 415)
            cross_origin = {"Content-Type": "application/json", "Origin": "https://other.example"}
            self.assertEqual(self.request("POST", "/api/actions", payload, cross_origin)[0], 403)
            local_origin = {"Content-Type": "application/json", "Origin": f"http://{self.server.authority}"}
            self.assertEqual(self.request("POST", "/api/actions", payload, local_origin)[0], 201)
            self.assertEqual(len(self.request_json("GET", "/api/actions")[1]["actions"]), 1)
