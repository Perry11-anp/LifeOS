from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import logging
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
from socketserver import TCPServer
import sqlite3
from tempfile import TemporaryDirectory
from typing import Callable
from urllib.parse import unquote, urlsplit

from .api_validation import ApiError, invalid
from .backup import BackupError, MAX_ARCHIVE_SIZE, MAX_BACKUP_SIZE, export_backup, file_digest, replace_records, reset_records, verified_backup
from .database import RecordValidationError, initialize_database
from .library import IMAGE_TYPES, MAX_IMAGE_BYTES, read_attachment
from .pages import MAX_BODY_BYTES, page_request
from .plan_api import delete_resource, not_found, read_resource, resource_path, write_resource
from .settings import read_settings, save_settings
from .windows_updates import WindowsUpdate


LOOPBACK = "127.0.0.1"
MAX_REQUEST_SIZE = 96 * 1024
MAX_IMAGE_REQUEST = MAX_REQUEST_SIZE + 4 * ((MAX_IMAGE_BYTES + 2) // 3)
LOGGER = logging.getLogger(__name__)


class LifeOSServer(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"

    def __init__(
        self, host: str, port: int, data_dir: Path, static_dir: Path,
        today: Callable[[], date], public_origin: str | None, windows_update: WindowsUpdate | None,
    ):
        self.data_dir = data_dir.resolve()
        self.static_dir = static_dir.resolve()
        self.today = today
        self.public_origin = public_origin
        self.windows_update = windows_update
        self.backup_key = secrets.token_bytes(32)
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
    public_origin: str | None = None,
    windows_update: WindowsUpdate | None = None,
) -> LifeOSServer:
    if host != LOOPBACK:
        raise ValueError("LifeOS 只能监听 127.0.0.1。")
    return LifeOSServer(host, port, Path(data_dir), Path(static_dir), today, public_origin, windows_update)


class LifeOSHandler(BaseHTTPRequestHandler):
    server: LifeOSServer
    timeout = 10
    backup_database_limit = MAX_BACKUP_SIZE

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

    def do_DELETE(self):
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
        if self.command in ("POST", "PATCH", "DELETE"):
            origins = self.headers.get_all("Origin", [])
            public_origin = self.server.public_origin
            expected_origin = public_origin or f"http://{self.server.authority}"
            if (public_origin is not None or origins) and origins != [expected_origin]:
                raise ApiError(HTTPStatus.FORBIDDEN, "请从 LifeOS 页面保存数据。")

        try:
            if path == "/api/backup" and self.command in ("GET", "HEAD"):
                self.download_backup()
                return
            if path in ("/api/backup/preview", "/api/backup/restore") and self.command == "POST":
                self.send_json(HTTPStatus.OK, self.process_backup(restore=path.endswith("/restore")))
                return
            if path.startswith("/api/attachments/") and self.command in ("GET", "HEAD"):
                _, attachment_id = resource_path(path)
                record = read_attachment(self.server.database_path, attachment_id)
                if record is None or record["media_type"] not in IMAGE_TYPES:
                    raise not_found("找不到图片。")
                self.send_content(HTTPStatus.OK, record["content"], record["media_type"])
                return
            status, payload = self.api_result(path, query)
        except BackupError as error:
            raise invalid(str(error)) from None
        except RecordValidationError as error:
            raise invalid(str(error)) from None
        except sqlite3.Error:
            LOGGER.exception("LifeOS database operation failed")
            if path == "/api/settings/reset":
                message = "重置失败，原有资料已保留。"
            elif self.command == "DELETE":
                message = "删除失败，请重试。"
            elif self.command in ("POST", "PATCH"):
                message = "保存失败，请重试。"
            else:
                message = "读取事项失败，请重试。"
            raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, message) from None
        self.send_json(status, payload)

    def api_result(self, path: str, query: str) -> tuple[HTTPStatus, dict]:
        if path == "/api/pages" or path.startswith("/api/pages/"):
            payload = None
            if self.command in ("POST", "PATCH"):
                payload = self.read_json(MAX_IMAGE_REQUEST if path.endswith("/images") else MAX_REQUEST_SIZE + MAX_BODY_BYTES)
            return page_request(self.server.database_path, self.server.today(), self.command, path, query, payload)
        windows_update = getattr(self.server, "windows_update", None)
        if windows_update and path == "/api/windows/update" and self.command == "GET":
            try:
                return HTTPStatus.OK, windows_update.check()
            except (OSError, ValueError, RecursionError) as error:
                raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "暂时无法检查 Windows 更新，请检查网络后重试。") from error
        if self.command == "DELETE":
            return HTTPStatus.OK, delete_resource(self.server.database_path, path)
        if self.command in ("GET", "HEAD"):
            if path == "/api/health":
                health = {"app": "LifeOS", "dataDirectory": str(self.server.data_dir)}
                if windows_update:
                    health["windowsVersion"] = windows_update.version
                return HTTPStatus.OK, health
            if path == "/api/settings":
                return HTTPStatus.OK, read_settings(self.server.database_path)
            return HTTPStatus.OK, read_resource(self.server.database_path, self.server.today(), path, query)
        if self.command in ("POST", "PATCH"):
            if path == "/api/settings/reset" and self.command == "POST":
                if self.read_json() != {"confirmation": "重置所有信息"}:
                    raise invalid("请输入完整的重置确认文字。")
                reset_records(self.server.database_path)
                return HTTPStatus.OK, read_settings(self.server.database_path)
            if path == "/api/settings" and self.command == "PATCH":
                return HTTPStatus.OK, save_settings(self.server.database_path, self.read_json())
            hobby_entry = path == "/api/hobby-entries" or path.startswith("/api/hobby-entries/")
            max_size = MAX_IMAGE_REQUEST if hobby_entry else MAX_REQUEST_SIZE
            result = write_resource(
                self.server.database_path, self.server.today(), path, self.command, self.read_json(max_size),
            )
            status = HTTPStatus.CREATED if self.command == "POST" else HTTPStatus.OK
            return status, result
        raise not_found()

    def read_json(self, max_size: int = MAX_REQUEST_SIZE) -> dict:
        if self.headers.get_content_type() != "application/json":
            raise ApiError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "请求必须使用 JSON 格式。")
        length = self.content_length(max_size)
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, RecursionError, TimeoutError):
            raise ApiError(HTTPStatus.BAD_REQUEST, "请求内容无效。") from None
        if not isinstance(payload, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "请求内容无效。")
        return payload

    def content_length(self, limit: int) -> int:
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,10}", lengths[0]):
            raise ApiError(HTTPStatus.BAD_REQUEST, "请求长度无效。")
        length = int(lengths[0])
        if length > limit:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "请求内容过长。")
        return length

    def download_backup(self):
        with TemporaryDirectory(prefix="lifeos-backup-export-") as directory:
            archive = Path(directory) / "backup.lifeos"
            try:
                export_backup(self.server.database_path, archive)
            except (OSError, sqlite3.Error) as error:
                raise BackupError("备份导出失败，请检查可用磁盘空间后重试。") from error
            filename = f"LifeOS-{self.server.today().isoformat()}.lifeos"
            try:
                self.send_headers(HTTPStatus.OK, archive.stat().st_size, "application/octet-stream",
                                  disposition=f'attachment; filename="{filename}"')
                if self.command != "HEAD":
                    with archive.open("rb") as stream:
                        shutil.copyfileobj(stream, self.wfile)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def process_backup(self, *, restore: bool) -> dict:
        if self.headers.get_content_type() != "application/octet-stream":
            raise ApiError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "请选择 LifeOS 备份文件。")
        confirmation = self.headers.get("X-LifeOS-Backup-Confirmation", "")
        if restore and not re.fullmatch("[0-9a-f]{64}", confirmation):
            raise invalid("请先验证备份并确认替换。")
        length = self.content_length(MAX_ARCHIVE_SIZE)
        if length < 1:
            raise invalid("备份文件为空。")
        with TemporaryDirectory(prefix="lifeos-backup-upload-") as directory:
            archive = Path(directory) / "upload.lifeos"
            try:
                with archive.open("wb") as output:
                    remaining = length
                    while remaining:
                        chunk = self.rfile.read(min(remaining, 1024 * 1024))
                        if not chunk:
                            raise BackupError("备份文件读取不完整，请重新选择。")
                        output.write(chunk)
                        remaining -= len(chunk)
                digest = file_digest(archive)
                token = hmac.digest(self.server.backup_key, bytes.fromhex(digest), "sha256").hex()
                if restore and not hmac.compare_digest(confirmation, token):
                    raise BackupError("备份内容已变化，请重新验证。")
                with verified_backup(archive, database_limit=self.backup_database_limit) as (source, metadata):
                    if restore:
                        replace_records(self.server.database_path, source)
                return {**metadata, "confirmation": token}
            except TimeoutError as error:
                raise BackupError("读取备份文件超时，请重试。") from error
            except OSError as error:
                raise BackupError("备份文件处理失败，请检查可用磁盘空间后重试。") from error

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
            self.send_headers(status, len(body), media_type)
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def send_headers(self, status: HTTPStatus, size: int, media_type: str, disposition: str | None = None):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'",
        )
        if disposition:
            self.send_header("Content-Disposition", disposition)
        self.end_headers()
