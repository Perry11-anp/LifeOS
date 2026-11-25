from base64 import b64decode, b64encode
from contextlib import closing, contextmanager
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile
from time import monotonic, sleep
import unittest
from unittest.mock import patch

from deploy.web import serve


ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "lifeos.example.test"
ORIGIN = f"https://{DOMAIN}"
PASSWORD = "lifeos-web-test-password"
CREDENTIALS = "Basic " + b64encode(f"lifeos:{PASSWORD}".encode()).decode()
PNG = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWU0AAAAASUVORK5CYII=")


def available_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def request(port, method, path, body=None, *, host=DOMAIN, credentials=CREDENTIALS, origins=(), headers=None):
    with closing(HTTPConnection("127.0.0.1", port, timeout=3)) as client:
        client.putrequest(method, path, skip_host=True)
        client.putheader("Host", host)
        if credentials is not None:
            client.putheader("Authorization", credentials)
        for origin in origins:
            client.putheader("Origin", origin)
        if body is not None:
            client.putheader("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            client.putheader(name, value)
        client.endheaders(body)
        with client.getresponse() as response:
            return response.status, response.headers, response.read()


def json_request(port, method, path, data=None, *, headers=None, **options):
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers = {**(headers or {}), "Content-Type": "application/json"}
    status, response_headers, body = request(port, method, path, body, headers=headers, **options)
    if response_headers.get("Content-Type", "").startswith("application/json"):
        body = json.loads(body)
    return status, body


def stop_process(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=10)
    else:
        process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            process.kill()
        else:
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)


class WebDeploymentConfigurationTests(unittest.TestCase):
    def test_missing_credentials_prevent_startup(self):
        with patch.dict(os.environ, {"LIFEOS_PUBLIC_DOMAIN": DOMAIN}, clear=True):
            with self.assertRaisesRegex(ValueError, "LIFEOS_PASSWORD_HASH"):
                serve()


class WebDeploymentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        caddy = shutil.which("caddy")
        if caddy is None:
            raise unittest.SkipTest("Caddy is required for the web deployment integration tests")
        cls.password_hash = subprocess.run(
            [caddy, "hash-password", "--plaintext", PASSWORD],
            check=True, capture_output=True, text=True, timeout=20,
        ).stdout.strip()

    @contextmanager
    def serve(self, data_dir):
        port = available_port()
        env = {
            **os.environ,
            "PORT": str(port),
            "LIFEOS_BIND_ADDRESS": "127.0.0.1",
            "LIFEOS_PUBLIC_DOMAIN": DOMAIN,
            "LIFEOS_DATA_DIR": str(data_dir),
            "LIFEOS_PASSWORD_HASH": self.password_hash,
        }
        with TemporaryFile() as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "deploy.web"], cwd=ROOT, env=env,
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=os.name != "nt",
            )
            try:
                deadline = monotonic() + 15
                while process.poll() is None and monotonic() < deadline:
                    try:
                        status, _, _ = request(port, "GET", "/healthz", credentials=None)
                    except (OSError, HTTPException):
                        sleep(0.05)
                        continue
                    if status == 204:
                        break
                    sleep(0.05)
                else:
                    stop_process(process)
                    log.seek(0)
                    self.fail(f"Web deployment did not become ready:\n{log.read().decode(errors='replace')}")
                yield port
            finally:
                stop_process(process)

    def test_gateway_protects_site_assets_and_api(self):
        with TemporaryDirectory() as profile, self.serve(Path(profile)) as port:
            status, _, body = request(port, "GET", "/healthz", credentials=None)
            self.assertEqual((status, body), (204, b""))
            railway_probe = {"host": "healthcheck.railway.app", "credentials": None}
            self.assertEqual(request(port, "GET", "/healthz", **railway_probe)[0], 204)
            self.assertEqual(request(port, "GET", "/api/health", **railway_probe)[0], 403)

            status, _, page = request(port, "GET", "/")
            self.assertEqual(status, 200)
            self.assertIn(b"<title>LifeOS</title>", page)
            script = re.search(rb'src="(/assets/[^" ]+\.js)"', page)
            self.assertIsNotNone(script, page)
            script_path = script.group(1).decode()

            for path in ("/", script_path, "/api/actions", "/api/backup", "/api/health"):
                with self.subTest(path=path):
                    status, headers, _ = request(port, "GET", path, credentials=None)
                    self.assertEqual(status, 401)
                    self.assertTrue(headers.get("WWW-Authenticate", "").startswith("Basic "))

            wrong_password = "Basic " + b64encode(b"lifeos:incorrect").decode()
            self.assertEqual(request(port, "GET", "/", credentials=wrong_password)[0], 401)
            self.assertEqual(request(port, "GET", "/", host="other.example.test")[0], 403)
            self.assertEqual(request(port, "GET", script_path)[0], 200)
            status, daily_plan = json_request(port, "GET", "/api/actions")
            self.assertEqual(status, 200)
            self.assertEqual(daily_plan["actions"], [])

    def test_writes_require_exact_origin_and_records_survive_restart(self):
        desktop = {"User-Agent": "LifeOS desktop test"}
        mobile = {"User-Agent": "LifeOS mobile test"}
        with TemporaryDirectory() as profile:
            with self.serve(Path(profile)) as port:
                status, created = json_request(
                    port, "POST", "/api/actions", {"title": "两台设备共用的事项"}, origins=(ORIGIN,), headers=desktop,
                )
                self.assertEqual(status, 201, created)
                day_path = f"/api/actions?date={created['date']}"
                action_path = f"/api/actions/{created['id']}"
                self.assertEqual(json_request(port, "GET", day_path, headers=mobile)[1]["actions"], [created])

                denied_origins = (
                    (), ("https://other.example.test",), (f"http://{DOMAIN}",), ("null",),
                    (ORIGIN, ORIGIN), (ORIGIN, "https://other.example.test"),
                )
                for origins in denied_origins:
                    with self.subTest(origins=origins):
                        status, _ = json_request(port, "POST", "/api/actions", {"title": "不得写入"}, origins=origins)
                        self.assertEqual(status, 403)
                self.assertEqual(request(port, "DELETE", action_path)[0], 403)
                self.assertEqual(json_request(port, "GET", day_path, headers=desktop)[1]["actions"], [created])

                completed = dict(created, completed=True)
                self.assertEqual(json_request(
                    port, "PATCH", action_path, {"completed": True}, origins=(ORIGIN,), headers=mobile,
                ), (200, completed))
                self.assertEqual(json_request(port, "GET", day_path, headers=desktop)[1]["actions"], [completed])

            with self.serve(Path(profile)) as port:
                self.assertEqual(json_request(port, "GET", day_path, headers=mobile)[1]["actions"], [completed])
                self.assertEqual(request(port, "DELETE", action_path, origins=(ORIGIN,))[0], 200)
                self.assertEqual(json_request(port, "GET", day_path)[1]["actions"], [])

    def test_backup_round_trip_through_authenticated_gateway(self):
        with TemporaryDirectory() as profile, self.serve(Path(profile)) as port:
            origins = (ORIGIN,)
            status, hobby = json_request(port, "POST", "/api/hobbies", {"name": "摄影"}, origins=origins)
            self.assertEqual(status, 201, hobby)
            status, entry = json_request(port, "POST", "/api/hobby-entries", {
                "hobbyId": hobby["id"], "name": "一张照片", "kind": "work", "date": "2026-11-25",
                "image": {"name": "pixel.png", "data": b64encode(PNG).decode()},
            }, origins=origins)
            self.assertEqual(status, 201, entry)
            attachment = f"/api/attachments/{entry['attachmentId']}"
            self.assertEqual(request(port, "GET", attachment, credentials=None)[0], 401)
            self.assertEqual(request(port, "GET", attachment)[2], PNG)

            status, headers, backup = request(port, "GET", "/api/backup")
            self.assertEqual(status, 200)
            self.assertIn(".lifeos", headers["Content-Disposition"])
            self.assertEqual(headers["Cache-Control"], "no-store")

            upload_headers = {"Content-Type": "application/octet-stream"}
            for path in ("/api/backup/preview", "/api/backup/restore"):
                with self.subTest(path=path):
                    self.assertEqual(request(
                        port, "POST", path, backup, headers=upload_headers, credentials=None, origins=origins,
                    )[0], 401)
            status, _, preview = request(
                port, "POST", "/api/backup/preview", backup, headers=upload_headers, origins=origins,
            )
            self.assertEqual(status, 200, preview)
            self.assertEqual(request(port, "DELETE", f"/api/hobby-entries/{entry['id']}", origins=origins)[0], 200)
            self.assertEqual(request(port, "GET", attachment)[0], 404)

            upload_headers["X-LifeOS-Backup-Confirmation"] = json.loads(preview)["confirmation"]
            status, _, restore = request(
                port, "POST", "/api/backup/restore", backup, headers=upload_headers, origins=origins,
            )
            self.assertEqual(status, 200, restore)
            self.assertEqual(request(port, "GET", attachment)[2], PNG)
