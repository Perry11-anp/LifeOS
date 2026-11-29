from __future__ import annotations

import argparse
import ctypes
import errno
import http.client
import json
import os
from pathlib import Path
import sys
from threading import Thread
from time import monotonic, sleep
from typing import Sequence
import webbrowser

from backend.server import create_server
from backend.windows_updates import WindowsUpdate


HOST = "127.0.0.1"
DEFAULT_PORT = 8765
FRONTEND_DIR = Path(__file__).resolve().parent / "frontend" / "dist"
STARTUP_TIMEOUT = 2.5


class LauncherError(Exception):
    pass


def default_data_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    local_root = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return local_root / "LifeOS"


def _read_health(port: int) -> dict:
    connection = http.client.HTTPConnection(HOST, port, timeout=0.25)
    try:
        connection.request("GET", "/api/health")
        with connection.getresponse() as response:
            if response.status == 200:
                data = json.loads(response.read(128 * 1024))
                if isinstance(data, dict):
                    return data
    except (OSError, http.client.HTTPException, RecursionError, ValueError):
        pass
    finally:
        connection.close()
    return {}


def _wait_until_ready(port: int, data_dir: Path) -> bool:
    expected_directory = os.path.normcase(str(data_dir))
    deadline = monotonic() + STARTUP_TIMEOUT
    while True:
        health = _read_health(port)
        actual_directory = health.get("dataDirectory")
        if (
            health.get("app") == "LifeOS"
            and isinstance(actual_directory, str)
            and os.path.normcase(actual_directory) == expected_directory
        ):
            return True
        if monotonic() >= deadline:
            return False
        sleep(0.05)


def _is_port_conflict(error: OSError) -> bool:
    windows_bind_errors = {10013, 10048}
    return (
        error.errno == errno.EADDRINUSE
        or error.errno in windows_bind_errors
        or getattr(error, "winerror", None) in windows_bind_errors
    )


def _homepage_is_ready(port: int) -> bool:
    connection = http.client.HTTPConnection(HOST, port, timeout=0.25)
    try:
        connection.request("HEAD", "/")
        with connection.getresponse() as response:
            return response.status == 200 and response.headers.get_content_type() == "text/html"
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def _open_homepage(port: int) -> None:
    if not webbrowser.open(f"http://{HOST}:{port}/", new=2):
        raise LauncherError("无法打开默认浏览器。请检查 Windows 的默认浏览器设置。")


def launch(port: int, data_dir: Path, *, no_browser: bool = False) -> None:
    data_dir = data_dir.resolve()
    update_config = FRONTEND_DIR / "windows-update.json"
    windows_update = WindowsUpdate.from_file(update_config) if update_config.is_file() else None
    try:
        server = create_server(HOST, port, data_dir=data_dir, static_dir=FRONTEND_DIR, windows_update=windows_update)
    except OSError as error:
        if not _is_port_conflict(error):
            raise
        if not _wait_until_ready(port, data_dir):
            raise LauncherError(
                f"端口 {port} 无法使用，可能已被其他程序或另一数据目录的 LifeOS 占用。"
                "关闭占用端口的程序后再启动。"
            ) from error
        if not _homepage_is_ready(port):
            raise LauncherError(
                "已运行的 LifeOS 无法加载首页。请在任务管理器中结束 LifeOS.exe，然后从桌面重新打开。"
            ) from error
        if not no_browser:
            _open_homepage(port)
        return

    with server:
        if not (FRONTEND_DIR / "index.html").is_file():
            raise LauncherError("找不到 LifeOS 页面文件。请重新构建应用或解压完整发布包。")
        worker = Thread(target=server.serve_forever, name="lifeos-http", daemon=True)
        worker.start()
        try:
            if not _wait_until_ready(port, data_dir):
                raise LauncherError("本地服务未能启动，请重新打开 LifeOS。")
            if not no_browser:
                _open_homepage(port)
            while worker.is_alive():
                sleep(0.5)
        finally:
            if worker.is_alive():
                server.shutdown()
                worker.join()


def _port_number(value: str) -> int:
    port = int(value)
    if 1 <= port <= 65535:
        return port
    raise argparse.ArgumentTypeError("端口必须介于 1 和 65535 之间。")


def _show_error(message: str, *, show_dialog: bool) -> None:
    if sys.stderr is not None:
        print(message, file=sys.stderr)
    if show_dialog and os.name == "nt":
        ctypes.windll.user32.MessageBoxW(None, message, "LifeOS", 0x10)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="启动 LifeOS 本地服务。")
    parser.add_argument("--port", type=_port_number, default=DEFAULT_PORT)
    parser.add_argument("--data-dir", type=Path, default=default_data_dir())
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    try:
        launch(args.port, args.data_dir, no_browser=args.no_browser)
    except KeyboardInterrupt:
        return 0
    except LauncherError as error:
        _show_error(str(error), show_dialog=not args.no_browser)
        return 1
    except Exception as error:
        _show_error(f"无法启动 LifeOS。\n{error}", show_dialog=not args.no_browser)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
