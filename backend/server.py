from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import mimetypes
import os
from pathlib import Path
import re
import socket
from socketserver import TCPServer
import sqlite3
from typing import Callable
from urllib.parse import parse_qs, unquote, urlsplit

from .database import (
    ACTION_TITLE_LIMIT,
    add_action,
    initialize_database,
    list_actions,
    update_action,
)


LOOPBACK = "127.0.0.1"
MAX_REQUEST_SIZE = 8192
LOGGER = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: HTTPStatus, message: str):
        super().__init__(message)
        self.status = status


class LifeOSServer(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"

    def __init__(self, host: str, port: int, data_dir: Path, static_dir: Path, today: Callable[[], date]):
        self.data_dir = data_dir.resolve()
        self.static_dir = static_dir.resolve()
        self.today = today
        super().__init__((host, port), LifeOSHandler)
        try:
            self.database_path = initialize_database(self.data_dir)
        except BaseException:
            self.server_close()
            raise

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    @property
    def authority(self) -> str:
        return LOOPBACK if self.server_port == 80 else f"{LOOPBACK}:{self.server_port}"


def create_server(
    host: str,
    port: int,
    *,
    data_dir: Path,
    static_dir: Path,
    today: Callable[[], date] = date.today,
) -> LifeOSServer:
    if host != LOOPBACK:
        raise ValueError("LifeOS 只能监听 127.0.0.1。")
    return LifeOSServer(host, port, Path(data_dir), Path(static_dir), today)


def valid_title(value: object) -> str:
    if not isinstance(value, str):
        raise ApiError(HTTPStatus.BAD_REQUEST, "请输入事项名称。")
    title = value.strip()
    if not 1 <= len(title) <= ACTION_TITLE_LIMIT or any(character in title for character in "\x00\r\n"):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"事项名称须为单行，长度为 1 至 {ACTION_TITLE_LIMIT} 个字符。")
    try:
        title.encode("utf-8")
    except UnicodeEncodeError:
        raise ApiError(HTTPStatus.BAD_REQUEST, "事项名称包含无效字符。") from None
    return title


class LifeOSHandler(BaseHTTPRequestHandler):
    server: LifeOSServer
    timeout = 10

    def log_message(self, format, *args):
        LOGGER.debug(format, *args)

    def do_GET(self):
        self.handle_request()

    def do_HEAD(self):
        self.handle_request()

    def do_POST(self):
        self.handle_request()

    def do_PATCH(self):
        self.handle_request()

    def handle_request(self):
        try:
            self.validate_host()
            try:
                target = urlsplit(self.path)
            except ValueError:
                raise ApiError(HTTPStatus.BAD_REQUEST, "请求地址无效。") from None
            if target.path == "/api" or target.path.startswith("/api/"):
                self.handle_api(target.path, target.query)
            elif self.command in ("GET", "HEAD"):
                self.serve_static(target.path)
            else:
                raise ApiError(HTTPStatus.NOT_FOUND, "找不到请求的页面。")
        except ApiError as error:
            self.send_json(error.status, {"error": str(error)})

    def validate_host(self):
        if self.headers.get_all("Host") != [self.server.authority]:
            raise ApiError(HTTPStatus.FORBIDDEN, "请从 LifeOS 本地入口打开应用。")

    def handle_api(self, path: str, query: str):
        if self.command in ("POST", "PATCH"):
            origin = self.headers.get("Origin")
            if origin is not None and origin != f"http://{self.server.authority}":
                raise ApiError(HTTPStatus.FORBIDDEN, "请从 LifeOS 页面保存数据。")

        try:
            status, payload = self.api_result(path, query)
        except sqlite3.Error:
            LOGGER.exception("LifeOS database operation failed")
            if self.command in ("POST", "PATCH"):
                message = "保存失败，请重试。"
            else:
                message = "读取事项失败，请重试。"
            raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, message) from None
        self.send_json(status, payload)

    def api_result(self, path: str, query: str) -> tuple[HTTPStatus, dict]:
        if self.command in ("GET", "HEAD") and path == "/api/health":
            return HTTPStatus.OK, {"app": "LifeOS", "dataDirectory": str(self.server.data_dir)}

        if self.command in ("GET", "HEAD") and path == "/api/actions":
            requested = parse_qs(query, keep_blank_values=True).get("date")
            if requested is None:
                selected_date = self.server.today().isoformat()
            else:
                if len(requested) != 1:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "每次只能查询一天的事项。")
                selected_date = self.parse_date(requested[0])
            actions = list_actions(self.server.database_path, selected_date)
            return HTTPStatus.OK, {"date": selected_date, "actions": actions}

        if self.command == "POST" and path == "/api/actions":
            payload = self.read_json()
            if payload.keys() != {"title"}:
                raise ApiError(HTTPStatus.BAD_REQUEST, "请输入事项名称。")
            title = valid_title(payload["title"])
            action = add_action(self.server.database_path, title, self.server.today().isoformat())
            return HTTPStatus.CREATED, action

        match = re.fullmatch(r"/api/actions/([1-9][0-9]{0,18})", path)
        if self.command == "PATCH" and match and int(match[1]) <= 2**63 - 1:
            payload = self.read_json()
            if not payload or payload.keys() - {"title", "completed"}:
                raise ApiError(HTTPStatus.BAD_REQUEST, "请选择要更正的事项内容。")
            title = valid_title(payload["title"]) if "title" in payload else None
            completed = payload.get("completed")
            if "completed" in payload and not isinstance(completed, bool):
                raise ApiError(HTTPStatus.BAD_REQUEST, "事项状态无效。")
            action = update_action(self.server.database_path, int(match[1]), title=title, completed=completed)
            if action is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "找不到该事项。")
            return HTTPStatus.OK, action

        raise ApiError(HTTPStatus.NOT_FOUND, "找不到请求的数据。")

    @staticmethod
    def parse_date(value: str) -> str:
        try:
            parsed = date.fromisoformat(value)
            if parsed.isoformat() == value:
                return value
        except ValueError:
            pass
        raise ApiError(HTTPStatus.BAD_REQUEST, "请输入有效的日期。")

    def read_json(self) -> dict:
        if self.headers.get_content_type() != "application/json":
            raise ApiError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "请求必须使用 JSON 格式。")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,10}", lengths[0]):
            raise ApiError(HTTPStatus.BAD_REQUEST, "请求长度无效。")
        length = int(lengths[0])
        if length > MAX_REQUEST_SIZE:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "请求内容过长。")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, RecursionError, TimeoutError):
            raise ApiError(HTTPStatus.BAD_REQUEST, "请求内容无效。") from None
        if not isinstance(payload, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "请求内容无效。")
        return payload

    def serve_static(self, path: str):
        root = self.server.static_dir
        try:
            relative_path = unquote(path).lstrip("/")
            if "\\" in relative_path or any(part in (".", "..") for part in relative_path.split("/")):
                raise ApiError(HTTPStatus.NOT_FOUND, "找不到请求的页面。")
            candidate = (root / relative_path).resolve()
            if not candidate.is_relative_to(root):
                raise ApiError(HTTPStatus.NOT_FOUND, "找不到请求的页面。")
            if candidate.is_dir() or (not candidate.is_file() and not candidate.suffix):
                candidate = (root / "index.html").resolve()
                if not candidate.is_relative_to(root):
                    raise ApiError(HTTPStatus.NOT_FOUND, "找不到请求的页面。")
            body = candidate.read_bytes()
        except (OSError, ValueError):
            raise ApiError(HTTPStatus.NOT_FOUND, "找不到请求的页面。") from None
        media_type = {
            ".css": "text/css; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
        }.get(candidate.suffix)
        self.send_content(HTTPStatus.OK, body, media_type or mimetypes.guess_type(candidate)[0] or "application/octet-stream")

    def send_json(self, status: HTTPStatus, payload: dict):
        self.send_content(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def send_content(self, status: HTTPStatus, body: bytes, media_type: str):
        try:
            self.send_response(status)
            self.send_header("Content-Type", media_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
