from datetime import datetime
from email.message import Message
from functools import lru_cache
import hmac
from io import BytesIO
import logging
import os
import re
from tempfile import SpooledTemporaryFile
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from backend.api_validation import ApiError
from backend.server import LifeOSHandler
from .android_updates import AndroidReleaseError, AndroidReleaseProvider
from .auth import CloudAuth
from .github_releases import ReleaseError
from .store import MAX_DATABASE_BYTES, SnapshotStore, SnapshotTooLarge
from .transfers import CHUNK_BYTES, MAX_PARTS, TransferError, TransferStore, TransferTooLarge
from .windows_updates import WindowsReleaseProvider


LOGGER = logging.getLogger(__name__)
PRIVATE_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
TRANSFER_ID = r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"
TRANSFER_PATH = re.compile(rf"/api/_transfers/({TRANSFER_ID})/([0-9]{{1,2}})")
TRANSFER_UPLOAD = re.compile(rf"({TRANSFER_ID})/([0-9]{{1,2}})")
READ_METHODS = ("GET", "HEAD")


class CapturedRequest(LifeOSHandler):
    backup_database_limit = MAX_DATABASE_BYTES

    def __init__(self, request, headers, incoming, outgoing, snapshot, config):
        self.command = request.method
        self.headers = headers
        self.rfile = incoming
        self.wfile = outgoing
        self.server = SimpleNamespace(
            database_path=snapshot.path,
            data_dir=snapshot.path.parent,
            public_origin=config.origin,
            backup_key=config.backup_key,
            today=lambda: datetime.now(config.time_zone).date(),
        )

    def send_headers(self, status, size, media_type, disposition=None):
        self.status = int(status)
        self.response_headers = {
            **PRIVATE_HEADERS,
            "Content-Type": media_type,
            "Content-Length": str(size),
        }
        if disposition:
            self.response_headers["Content-Disposition"] = disposition

    def content_length(self, limit):
        if self.path.startswith("/api/backup/"):
            limit = min(limit, MAX_DATABASE_BYTES + 1024 * 1024)
        return super().content_length(limit)


@lru_cache(maxsize=1)
def configuration():
    origin = os.environ.get("LIFEOS_ORIGIN")
    if not origin and (host := os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")):
        origin = f"https://{host}"
    parsed = urlsplit(origin or "")
    if parsed.scheme != "https" or not parsed.hostname or origin != f"https://{parsed.netloc}" or parsed.username:
        raise ValueError("LIFEOS_ORIGIN must be the canonical HTTPS origin")
    secret = os.environ["LIFEOS_SESSION_SECRET"]
    dsn = os.environ["LIFEOS_DATABASE_URL"]
    owner = UUID(os.environ["LIFEOS_OWNER_ID"])
    public_id = os.environ.get("LIFEOS_PUBLIC_OWNER_ID")
    public_owner = UUID(public_id) if public_id else None
    if public_owner == owner:
        raise ValueError("LIFEOS_PUBLIC_OWNER_ID must differ from LIFEOS_OWNER_ID")
    release_repository = os.environ.get("LIFEOS_ANDROID_GITHUB_REPOSITORY")
    release_token = os.environ.get("LIFEOS_ANDROID_RELEASE_TOKEN")
    return SimpleNamespace(
        origin=origin,
        public_owner=str(public_owner) if public_owner is not None else None,
        auth=CloudAuth(os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_PUBLISHABLE_KEY", ""),
                       str(owner), secret, device_key_hash=os.environ.get("LIFEOS_DEVICE_KEY_HASH"))
        if public_owner is None else None,
        android_release=AndroidReleaseProvider(release_repository, release_token)
        if public_owner is None and release_repository and release_token else None,
        windows_release=WindowsReleaseProvider(release_repository, release_token)
        if release_repository and release_token else None,
        snapshots=SnapshotStore(dsn),
        transfers=TransferStore(dsn),
        backup_key=hmac.digest(secret.encode(), b"lifeos-backup-confirmation", "sha256"),
        time_zone=ZoneInfo(os.environ.get("LIFEOS_TIME_ZONE", "Asia/Shanghai")),
    )


def problem(status: int, message: str):
    return JSONResponse({"error": message}, status_code=status, headers=PRIVATE_HEADERS)


def dispatch(request: Request, path: str, body: bytes):
    try:
        config = configuration()
        if request.method not in READ_METHODS and request.headers.getlist("origin") != [config.origin]:
            return problem(403, "请从 LifeOS 应用保存数据。")
        if path == "/api/windows/release":
            if request.method != "GET":
                return problem(405, "请求方法不受支持。")
            provider = getattr(config, "windows_release", None)
            if provider is None:
                return problem(503, "Windows 应用更新尚未配置。")
            try:
                version = provider.latest_version()
            except ReleaseError:
                return problem(503, "暂时无法获取 Windows 更新，请稍后重试。")
            return JSONResponse({"version": version}, headers={
                **PRIVATE_HEADERS, "Cache-Control": "public, max-age=60, s-maxage=60",
            })
        headers = dict(request.headers)
        if cookies := request.headers.getlist("cookie"):
            headers["cookie"] = "; ".join(cookies)
        if path.startswith("/api/auth/"):
            if config.auth is None:
                return problem(404, "找不到此功能。")
            result = config.auth.handle(request.method, path, headers, body)
            if result is None:
                return problem(404, "找不到此功能。")
            status, data, extra_headers = result
            response = JSONResponse(data, status_code=status, headers=PRIVATE_HEADERS)
            for name, value in extra_headers:
                response.headers.append(name, value)
            return response
        owner = config.public_owner if config.auth is None else config.auth.owner(headers)
        if owner is None:
            return problem(401, "请先验证 LifeOS 访问权限。")
        if path == "/api/android/release":
            if config.public_owner is not None:
                return problem(404, "找不到此功能。")
            if request.method != "GET":
                return problem(405, "请求方法不受支持。")
            if request.query_params.keys() - {"download"} or len(request.query_params.getlist("download")) > 1:
                return problem(400, "更新请求参数无效。")
            download = request.query_params.get("download")
            if download not in (None, "1"):
                return problem(400, "更新请求参数无效。")
            provider = getattr(config, "android_release", None)
            if provider is None:
                return problem(503, "Android 应用更新尚未配置。")
            try:
                release = provider.latest(include_download_url=download == "1")
            except AndroidReleaseError:
                return problem(503, "暂时无法获取 Android 更新，请稍后重试。")
            return JSONResponse(release, headers=PRIVATE_HEADERS)
        if path == "/api/health" and request.method in READ_METHODS:
            return JSONResponse({"app": "LifeOS"}, headers=PRIVATE_HEADERS)
        if path.startswith("/api/_transfers/"):
            return transfer_request(request, path, body, config.transfers, owner)
        if request.method not in (*READ_METHODS, "POST", "PATCH", "DELETE"):
            return problem(405, "此请求方式不可用。")
        return lifeos_request(request, path, body, config, owner)
    except ApiError as error:
        return problem(error.status, str(error))
    except (SnapshotTooLarge, TransferTooLarge) as error:
        return problem(413, str(error))
    except TransferError as error:
        return problem(400, str(error))
    except Exception as error:
        LOGGER.error("Cloud request failed (%s)", type(error).__name__)
        return problem(503, "云端服务暂时无法处理请求，请稍后重试。")


def transfer_request(request, path, body, transfers, owner):
    match = TRANSFER_PATH.fullmatch(path)
    if match is None or int(match[2]) >= MAX_PARTS:
        return problem(404, "找不到传输文件。")
    transfer_id, index = match[1], int(match[2])
    if request.method == "PUT":
        transfers.put_upload(owner, transfer_id, index, body)
        return Response(status_code=204, headers=PRIVATE_HEADERS)
    if request.method == "DELETE" and index == 0:
        transfers.release_download(owner, transfer_id)
        return Response(status_code=204, headers=PRIVATE_HEADERS)
    if request.method == "GET":
        chunk = transfers.get_download(owner, transfer_id, index)
        if chunk is not None:
            return Response(chunk, media_type="application/octet-stream", headers=PRIVATE_HEADERS)
    return problem(404, "找不到传输文件，或文件已过期。")


def lifeos_request(request, path, body, config, owner):
    if path == "/api/backup" and request.query_params.get("native") == "1" and request.method in READ_METHODS:
        day = datetime.now(config.time_zone).date().isoformat()
        return Response(b"\0", media_type="application/octet-stream", headers={
            **PRIVATE_HEADERS,
            "Content-Disposition": f'attachment; filename="LifeOS-{day}.lifeos"',
        })
    headers = Message()
    for name, value in request.headers.items():
        if name not in ("content-length", "x-lifeos-upload"):
            headers[name] = value
    write = request.method not in READ_METHODS and path != "/api/backup/preview"
    with (SpooledTemporaryFile(max_size=CHUNK_BYTES) as upload,
          SpooledTemporaryFile(max_size=CHUNK_BYTES) as download):
        if transfer := request.headers.get("x-lifeos-upload"):
            match = TRANSFER_UPLOAD.fullmatch(transfer)
            if match is None or body or request.method not in ("POST", "PATCH"):
                return problem(400, "文件传输参数无效。")
            size = config.transfers.take_upload(owner, match[1], int(match[2]), upload)
            upload.seek(0)
            incoming = upload
        else:
            size = len(body)
            incoming = BytesIO(body)
        headers["Content-Length"] = str(size)
        with config.snapshots.workspace(owner, write=write) as snapshot:
            request_handler = CapturedRequest(request, headers, incoming, download, snapshot, config)
            request_handler.path = path
            request_handler.handle_api(path, request.url.query)
            if write and request_handler.status < 400:
                snapshot.save()
        return cloud_response(request_handler, download, config.transfers, owner)


def cloud_response(request, download, transfers, owner):
    headers = request.response_headers
    size = download.tell()
    download.seek(0)
    if size <= CHUNK_BYTES:
        return Response(download.read(), status_code=request.status, headers=headers)
    transfer_id, parts = transfers.stage_download(owner, download)
    manifest = {"transferId": transfer_id, "parts": parts, "mediaType": headers["Content-Type"]}
    chunked_headers = {**PRIVATE_HEADERS, "X-LifeOS-Download": "chunked"}
    if "Content-Disposition" in headers:
        manifest["disposition"] = headers["Content-Disposition"]
        chunked_headers["Content-Disposition"] = headers["Content-Disposition"]
    return JSONResponse(manifest, status_code=request.status, headers=chunked_headers)
