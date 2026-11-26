from base64 import urlsafe_b64encode
from collections.abc import Mapping
from http import HTTPStatus
from http.client import HTTPException
import hmac
import json
import re
from secrets import token_urlsafe
from time import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID


COOKIE_NAME = "__Host-LifeOSSession"
SESSION_SECONDS = 12 * 60 * 60
SESSION_PATTERN = re.compile(r"v1\.([0-9]{1,12})\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}")
SESSION_PATH = "/api/auth/session"
LOGIN_PATH = "/api/auth/login"
LOGOUT_PATH = "/api/auth/logout"
AUTH_METHODS = {SESSION_PATH: "GET", LOGIN_PATH: "POST", LOGOUT_PATH: "POST"}
INVALID_LOGIN = {"error": "登录失败，请检查邮箱和密码。"}
PROVIDER_ERROR = {"error": "登录服务暂时不可用，请稍后重试。"}


class NoAuthRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class CloudAuth:
    def __init__(self, supabase_url: str, publishable_key: str, owner_id: str, session_secret: str):
        url = urlsplit(supabase_url)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.path not in ("", "/") or url.query or url.fragment):
            raise ValueError("Supabase URL 必须是 HTTPS 项目地址。")
        if not publishable_key.strip() or not publishable_key.isascii() or any(c.isspace() for c in publishable_key):
            raise ValueError("请提供 Supabase publishable key。")
        self._owner_id = str(UUID(owner_id))
        self._secret = session_secret.encode()
        if len(self._secret) < 32:
            raise ValueError("会话密钥必须至少有 32 字节。")
        self._token_url = f"https://{url.netloc}/auth/v1/token?grant_type=password"
        self._publishable_key = publishable_key
        self._opener = build_opener(NoAuthRedirects())

    def _signature(self, claims: str) -> str:
        signed = f"LifeOS session:{self._owner_id}:{claims}".encode("ascii")
        return urlsafe_b64encode(hmac.digest(self._secret, signed, "sha256")).rstrip(b"=").decode("ascii")

    def owner(self, headers: Mapping[str, str]) -> str | None:
        fields = (item.strip() for item in headers.get("cookie", "").split(";"))
        prefix = f"{COOKIE_NAME}="
        cookies = [field[len(prefix):] for field in fields if field.startswith(prefix)]
        if len(cookies) != 1:
            return None
        match = SESSION_PATTERN.fullmatch(cookies[0])
        if not match or int(match[1]) <= int(time()):
            return None
        claims, signature = cookies[0].rsplit(".", 1)
        return self._owner_id if hmac.compare_digest(signature, self._signature(claims)) else None

    @staticmethod
    def _cookie(value: str, max_age: int) -> tuple[str, str]:
        return "Set-Cookie", f"{COOKIE_NAME}={value}; Path=/; Max-Age={max_age}; HttpOnly; Secure; SameSite=Strict"

    def _exchange_password(self, email: str, password: str) -> tuple[int, dict]:
        request = Request(
            self._token_url, method="POST", data=json.dumps({"email": email, "password": password}).encode(),
            headers={"apikey": self._publishable_key, "Accept": "application/json", "Content-Type": "application/json"},
        )
        try:
            with self._opener.open(request, timeout=10) as response:
                payload = json.loads(response.read(64 * 1024))
        except HTTPError as error:
            error.close()
            if error.code in (400, 401, 403, 422):
                return HTTPStatus.UNAUTHORIZED, INVALID_LOGIN
            if error.code == 429:
                return HTTPStatus.TOO_MANY_REQUESTS, {"error": "登录尝试过多，请稍后重试。"}
            return HTTPStatus.BAD_GATEWAY, PROVIDER_ERROR
        except (OSError, HTTPException, ValueError, RecursionError):
            return HTTPStatus.BAD_GATEWAY, PROVIDER_ERROR

        user = payload.get("user") if isinstance(payload, dict) else None
        access_token = payload.get("access_token") if isinstance(payload, dict) else None
        if not isinstance(user, dict) or not isinstance(access_token, str) or not access_token:
            return HTTPStatus.BAD_GATEWAY, PROVIDER_ERROR
        if user.get("id") != self._owner_id:
            return HTTPStatus.UNAUTHORIZED, INVALID_LOGIN
        return HTTPStatus.OK, {"authenticated": True}

    def handle(
        self, method: str, path: str, headers: Mapping[str, str], body: bytes,
    ) -> tuple[int, dict, list[tuple[str, str]]] | None:
        allowed = AUTH_METHODS.get(path)
        if allowed is None:
            return None
        response_headers = [("Cache-Control", "no-store")]
        if method != allowed:
            return HTTPStatus.METHOD_NOT_ALLOWED, {"error": "请求方法不受支持。"}, [*response_headers, ("Allow", allowed)]
        if path == SESSION_PATH:
            authenticated = self.owner(headers) is not None
            status = HTTPStatus.OK if authenticated else HTTPStatus.UNAUTHORIZED
            return status, {"authenticated": authenticated}, response_headers
        if path == LOGOUT_PATH:
            return HTTPStatus.OK, {"authenticated": False}, [*response_headers, self._cookie("", 0)]
        content_type = headers.get("content-type", "").partition(";")[0].strip().lower()
        if content_type != "application/json":
            return HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "登录请求必须使用 JSON 格式。"}, response_headers
        if len(body) > 8192:
            return HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "登录请求过大。"}, response_headers
        try:
            data = json.loads(body.decode("utf-8"))
        except (ValueError, RecursionError):
            return HTTPStatus.BAD_REQUEST, {"error": "请输入邮箱和密码。"}, response_headers
        email = data.get("email") if isinstance(data, dict) else None
        password = data.get("password") if isinstance(data, dict) else None
        if (not isinstance(email, str) or not email.strip() or len(email) > 254
                or not isinstance(password, str) or not password or len(password) > 4096):
            return HTTPStatus.BAD_REQUEST, {"error": "请输入邮箱和密码。"}, response_headers

        status, payload = self._exchange_password(email.strip(), password)
        if status != HTTPStatus.OK:
            return status, payload, response_headers
        claims = f"v1.{int(time()) + SESSION_SECONDS}.{token_urlsafe(16)}"
        value = f"{claims}.{self._signature(claims)}"
        return status, payload, [*response_headers, self._cookie(value, SESSION_SECONDS)]
