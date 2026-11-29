import json
import re
from urllib.request import Request, build_opener

from backend.update_http import NoRedirects


class ReleaseError(Exception):
    pass


class GitHubReleases:
    error_type = ReleaseError
    user_agent = "LifeOS-Updater"

    def __init__(self, repository: str, token: str):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("GitHub 发布仓库必须是 owner/repository。")
        if not token.strip():
            raise ValueError("GitHub 发布令牌不能为空。")
        self._repository = repository
        self._token = token
        self._opener = build_opener(NoRedirects())

    def _headers(self, accept: str) -> dict[str, str]:
        return {
            "Accept": accept,
            "Authorization": f"Bearer {self._token}",
            "User-Agent": self.user_agent,
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _request_json(self, url: str) -> dict:
        request = Request(url, headers=self._headers("application/vnd.github+json"))
        limit = 1024 * 1024
        try:
            with self._opener.open(request, timeout=7) as response:
                body = response.read(limit + 1)
        except OSError as error:
            raise self.error_type("无法读取发布信息。") from error
        if len(body) > limit:
            raise self.error_type("发布信息过大。")
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            raise self.error_type("发布信息格式无效。") from None
        if not isinstance(payload, dict):
            raise self.error_type("发布信息格式无效。")
        return payload
