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
            self.assertEqual(self.request_json("GET", day_actions), (200, {"today": "2026-11-22", "date": "2026-11-22", "actions": []}))
            status, created = self.request_json("POST", day_actions, {"title": " 取快递 "})
            self.assertEqual(status, 201)
            self.assertEqual(created, {"id": created["id"], "title": "取快递", "date": "2026-11-22", "completed": False})
            action_path = f"{day_actions}/{created['id']}"
            completed = dict(created, completed=True)
            self.assertEqual(self.request_json("PATCH", action_path, {"completed": True}), (200, completed))

            self.today = date(2026, 11, 23)
            self.assertEqual(self.request_json("GET", day_actions), (200, {"today": "2026-11-23", "date": "2026-11-23", "actions": []}))
            status, next_day = self.request_json("POST", day_actions, {"title": "收邮件"})
            self.assertEqual((status, next_day["date"]), (201, "2026-11-23"))
            with self.assertRaises(OSError):
                create_server("127.0.0.1", port, data_dir=self.data_dir, static_dir=self.static_dir).server_close()

        with self.run_server(port):
            yesterday = day_actions + "?date=2026-11-22"
            self.assertEqual(self.request_json("GET", yesterday), (200, {"today": "2026-11-23", "date": "2026-11-22", "actions": [completed]}))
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

    def create_record(self, resource, data):
        status, result = self.request_json("POST", f"/api/{resource}", data)
        self.assertEqual(status, 201, result)
        return result

    def test_linked_practice_and_annual_outcome_share_records_across_views(self):
        with self.run_server():
            dream = self.create_record("dreams", {"title": "演奏喜欢的音乐", "reason": "记录每天的进步"})
            annual = self.create_record("annual-goals", {
                "year": 2026, "title": "弹熟 3 首曲子", "dreamId": dream["id"], "unit": "首", "target": 3,
            })
            next_year = self.create_record("annual-goals", {"year": 2027, "title": "学即兴伴奏", "dreamId": dream["id"]})
            month = self.create_record("month-goals", {
                "annualGoalId": annual["id"], "month": "2026-11", "title": "第一首曲子", "expected": "完整弹奏",
            })
            skill = self.create_record("skills", {"name": "钢琴"})
            practice = self.create_record("actions", {
                "kind": "practice", "title": "练习第一首曲子", "skillId": skill["id"], "monthGoalId": month["id"],
                "difficulty": "左手换把", "method": "慢速分手练习",
            })
            action = self.create_record("actions", {"kind": "plan", "title": "核对谱子", "monthGoalId": month["id"]})
            errand = self.create_record("actions", {"title": "取快递"})
            self.assertEqual(self.request_json("GET", "/api/actions")[1]["actions"], [practice, action, errand])
            initial = self.request_json("GET", "/api/planning")[1]
            self.assertEqual((initial["today"], initial["year"], initial["years"]), ("2026-11-22", 2026, [2027, 2026]))
            self.assertEqual(initial["dreams"], [dream])
            self.assertEqual(initial["dreamLinks"], [
                {"id": next_year["id"], "dreamId": dream["id"], "year": 2027, "title": next_year["title"]},
                {"id": annual["id"], "dreamId": dream["id"], "year": 2026, "title": annual["title"]},
            ])
            self.assertEqual(initial["actions"], [practice, action])
            self.assertEqual(self.request_json("GET", "/api/planning?year=2027")[1]["annualGoals"], [next_year])
            self.assertEqual((practice["monthGoalId"], practice["annualYear"], practice["scheduled"]), (month["id"], 2026, True))

            practice_url = f"/api/actions/{practice['id']}"
            result = {"minutes": 30, "practicedOn": "2026-11-22", "feedback": "左手顺了", "nextStep": "合手慢弹"}
            self.assertEqual(self.request_json("PATCH", practice_url, {"completed": True})[0], 400)
            for _ in range(2):
                status, completed = self.request_json("PATCH", practice_url, {"result": result})
                self.assertEqual((status, completed["completed"], completed["result"]), (200, True, result))
            corrected = dict(result, minutes=25)
            status, completed = self.request_json("PATCH", practice_url, {"result": corrected})
            self.assertEqual((status, completed["result"]), (200, corrected))
            self.assertEqual(self.request_json("GET", "/api/practice")[1]["actions"], [completed])
            self.assertEqual(self.request_json("GET", practice_url), (200, completed))
            self.assertEqual(self.request_json("PATCH", practice_url, {"completed": False})[0], 400)
            with closing(connect(self.server.database_path)) as connection:
                self.assertEqual(tuple(connection.execute("SELECT COUNT(*), SUM(minutes) FROM practice_results").fetchone()), (1, 25))

            updated_plan = self.request_json("GET", "/api/planning")[1]
            self.assertEqual(updated_plan["actions"], [completed, action])
            self.assertEqual((updated_plan["annualGoals"][0]["achieved"], updated_plan["annualGoals"][0]["completed"]), (0, False))
            target_path = f"/api/annual-goals/{annual['id']}"
            self.assertEqual(self.request_json("PATCH", target_path, {"achieved": 1})[1]["achieved"], 1)
            self.assertTrue(self.request_json("PATCH", target_path, {"achieved": 3})[1]["completed"])
            month_path = f"/api/month-goals/{month['id']}"
            self.assertEqual(self.request_json("PATCH", month_path, {"review": "下月录音"})[1]["review"], "下月录音")

            action_url = f"/api/actions/{action['id']}"
            status, moved = self.request_json("PATCH", action_url, {"date": "2026-11-23"})
            self.assertEqual((status, moved["date"], moved["annualYear"]), (200, "2026-11-23", 2026))
            self.assertEqual(self.request_json("GET", "/api/actions")[1]["actions"], [completed, errand])
            self.assertEqual(self.request_json("GET", "/api/actions?date=2026-11-23")[1]["actions"], [moved])
            self.assertEqual(self.request_json("PATCH", f"/api/actions/{errand['id']}", {"completed": True})[1]["completed"], True)

    def test_direct_practice_uses_actual_date_without_creating_home_items(self):
        with self.run_server():
            skill = self.create_record("skills", {"name": "速写"})
            log = {
                "kind": "practice", "title": "练习人物比例", "skillId": skill["id"],
                "result": {"minutes": 12, "practicedOn": "2026-11-21", "feedback": "加粗轮廓"},
            }
            first = self.create_record("actions", log)
            second = self.create_record("actions", log)
            self.assertNotEqual(first["id"], second["id"])
            self.assertEqual((first["completed"], first["scheduled"], first["date"]), (True, False, "2026-11-21"))
            self.assertEqual(self.request_json("GET", "/api/actions?date=2026-11-21")[1]["actions"], [])
            self.assertEqual(self.request_json("GET", "/api/actions")[1]["actions"], [])
            self.assertEqual(self.request_json("GET", "/api/practice")[1]["actions"], [first, second])

    def test_creates_practice_with_full_length_multibyte_notes(self):
        with self.run_server():
            skill = self.create_record("skills", {"name": "钢琴"})
            note = "练习曲🎹" * 500
            result = {"minutes": 12, "practicedOn": "2026-11-22", "feedback": note, "nextStep": note}
            practice = self.create_record("actions", {
                "kind": "practice", "title": "练习和弦", "skillId": skill["id"], "method": note, "result": result,
            })
            self.assertEqual((practice["method"], practice["result"]), (note, result))
            result["feedback"] += "。"
            self.assertEqual(self.request_json("PATCH", f"/api/actions/{practice['id']}", {"result": result})[0], 400)

    def test_rejected_practice_commit_rolls_back_both_completion_and_result(self):
        with self.run_server():
            skill = self.create_record("skills", {"name": "钢琴"})
            practice = self.create_record("actions", {"kind": "practice", "title": "弹音阶", "skillId": skill["id"]})
            practice_path = f"/api/actions/{practice['id']}"
            with closing(connect(self.server.database_path)) as connection, connection:
                connection.execute("""
                    CREATE TABLE practice_test_references (
                        action_id INTEGER REFERENCES actions(id) DEFERRABLE INITIALLY DEFERRED
                    )
                """)
                connection.execute("""
                    CREATE TRIGGER rejected_practice_result AFTER INSERT ON practice_results
                    BEGIN INSERT INTO practice_test_references (action_id) VALUES (-1); END
                """)
            result = {"result": {"minutes": 30, "practicedOn": "2026-11-22"}}
            with self.assertLogs("backend.server", level="ERROR"):
                self.assertEqual(self.request_json("PATCH", practice_path, result)[0], 500)
            self.assertEqual(self.request_json("GET", practice_path), (200, practice))
            with closing(connect(self.server.database_path)) as connection, connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM practice_results").fetchone()[0], 0)
                connection.execute("DROP TRIGGER rejected_practice_result")
            self.assertEqual(self.request_json("PATCH", practice_path, result)[1]["completed"], True)

    def test_planning_rejects_invalid_year_and_references_and_supports_stage_outcomes(self):
        with self.run_server():
            goal = self.create_record("annual-goals", {"year": 2026, "title": "公开演奏"})
            annual_path = f"/api/annual-goals/{goal['id']}"
            changes = {"progress": "完成首次合奏\n录音已归档", "completed": True}
            self.assertEqual(self.request_json("PATCH", annual_path, changes), (200, {**goal, **changes}))
            for changes in ({"achieved": 1}, {"dreamId": 999}, {"unit": "首"}, {"year": True}):
                self.assertEqual(self.request_json("PATCH", annual_path, changes)[0], 400)
            for month in ("2026-3", "2026-13", "2027-01"):
                self.assertEqual(self.request_json("POST", "/api/month-goals", {
                    "annualGoalId": goal["id"], "month": month, "title": "试演",
                })[0], 400)
            self.create_record("month-goals", {"annualGoalId": goal["id"], "month": "2026-12", "title": "试演"})
            self.assertEqual(self.request_json("PATCH", annual_path, {"year": 2027})[0], 400)
            self.assertEqual(self.request_json("GET", "/api/planning?year=0")[0], 400)
            self.assertEqual(self.request_json("POST", "/api/actions", {
                "title": "尝试练习", "kind": "practice", "skillId": 999,
            })[0], 400)
