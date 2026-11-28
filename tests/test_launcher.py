from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

import launcher


@contextmanager
def serve_health(payload, *, homepage_status=200, homepage_content_type="text/html; charset=utf-8"):
    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/api/health":
                self.send_error(404)
                return
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_HEAD(self):
            if self.path != "/":
                self.send_error(404)
                return
            self.send_response(homepage_status)
            self.send_header("Content-Type", homepage_content_type)
            self.end_headers()

        def log_message(self, format, *args):
            pass

    class HealthServer(ThreadingHTTPServer):
        allow_reuse_address = False

    with HealthServer((launcher.HOST, 0), HealthHandler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join()


class LauncherTests(unittest.TestCase):
    def test_default_entry_uses_fixed_port_and_current_users_data_directory(self):
        with TemporaryDirectory() as local_app_data:
            with patch.dict(os.environ, {"LOCALAPPDATA": local_app_data}):
                with patch.object(launcher, "launch") as launch:
                    self.assertEqual(launcher.main([]), 0)

        launch.assert_called_once_with(
            8765, Path(local_app_data) / "LifeOS", no_browser=False
        )

    def test_first_start_waits_for_healthy_server_before_opening_browser(self):
        with socket.socket() as probe:
            probe.bind((launcher.HOST, 0))
            port = probe.getsockname()[1]
        with TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            (directory / "index.html").write_text("<title>LifeOS</title>", encoding="utf-8")
            data_dir = directory / "data"

            def open_browser(url, *, new):
                self.assertEqual(url, f"http://127.0.0.1:{port}/")
                self.assertEqual(new, 2)
                self.assertEqual(
                    launcher._read_health(port),
                    {"app": "LifeOS", "dataDirectory": str(data_dir)},
                )
                return False

            with patch.object(launcher, "FRONTEND_DIR", directory):
                with patch.object(launcher.webbrowser, "open", side_effect=open_browser) as browser:
                    with self.assertRaisesRegex(launcher.LauncherError, "无法打开默认浏览器"):
                        launcher.launch(port, data_dir)
                browser.assert_called_once()
            self.assertEqual(launcher._read_health(port), {})

    def test_missing_frontend_fails_before_opening_browser(self):
        with socket.socket() as probe:
            probe.bind((launcher.HOST, 0))
            port = probe.getsockname()[1]
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            with patch.object(launcher, "FRONTEND_DIR", directory):
                with patch.object(launcher.webbrowser, "open") as browser:
                    with self.assertRaisesRegex(launcher.LauncherError, "找不到 LifeOS 页面文件"):
                        launcher.launch(port, directory / "data")
                browser.assert_not_called()

    def test_second_start_reopens_matching_instance_in_default_browser(self):
        with TemporaryDirectory() as temp:
            data_dir = Path(temp).resolve()
            with serve_health({"app": "LifeOS", "dataDirectory": str(data_dir)}) as port:
                with patch.object(launcher.webbrowser, "open", return_value=True) as open_browser:
                    launcher.launch(port, data_dir)

        open_browser.assert_called_once_with(f"http://127.0.0.1:{port}/", new=2)

    def test_matching_instance_with_unavailable_homepage_does_not_open_browser(self):
        with TemporaryDirectory() as temp:
            data_dir = Path(temp).resolve()
            health = {"app": "LifeOS", "dataDirectory": str(data_dir)}
            for status in (404, 200):
                with (
                    self.subTest(status=status),
                    serve_health(health, homepage_status=status, homepage_content_type="application/json") as port,
                    patch.object(launcher.webbrowser, "open") as browser,
                ):
                    with self.assertRaisesRegex(launcher.LauncherError, "已运行的 LifeOS 无法加载首页"):
                        launcher.launch(port, data_dir)
                    browser.assert_not_called()

    def test_foreign_service_and_other_profile_fail_without_opening_browser(self):
        with TemporaryDirectory() as temp:
            data_dir = Path(temp).resolve()
            for payload in (
                {"app": "Other", "dataDirectory": str(data_dir)},
                {"app": "LifeOS", "dataDirectory": str(data_dir / "another-profile")},
            ):
                with self.subTest(payload=payload), serve_health(payload) as port:
                    with patch.object(launcher, "STARTUP_TIMEOUT", 0):
                        with patch.object(launcher.webbrowser, "open") as open_browser:
                            with self.assertRaisesRegex(launcher.LauncherError, str(port)):
                                launcher.launch(port, data_dir)
                        open_browser.assert_not_called()

    def test_probe_retries_while_matching_instance_is_starting(self):
        with TemporaryDirectory() as temp:
            data_dir = Path(temp).resolve()
            health = {"app": "LifeOS", "dataDirectory": str(data_dir)}
            with patch.object(launcher, "_read_health", side_effect=[{}, health]) as read:
                with patch.object(launcher, "sleep"):
                    self.assertTrue(launcher._wait_until_ready(8765, data_dir))

        self.assertEqual(read.call_count, 2)

    def test_no_browser_mode_reports_error_through_exit_status(self):
        error = launcher.LauncherError("端口无法使用")
        with patch.object(launcher, "launch", side_effect=error) as launch:
            with patch.object(launcher, "_show_error") as show_error:
                result = launcher.main(["--port", "9000", "--data-dir", "isolated", "--no-browser"])
        self.assertEqual(result, 1)
        launch.assert_called_once_with(9000, Path("isolated"), no_browser=True)
        show_error.assert_called_once_with(str(error), show_dialog=False)
