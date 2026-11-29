import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from .update_http import NoRedirects


WINDOWS_RELEASE_TAG = "lifeos-windows-updates"
WINDOWS_VERSION = r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}"
WINDOWS_INSTALLER = re.compile(rf"LifeOS-Windows-x64-({WINDOWS_VERSION})-Setup\.exe")
GITHUB_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")


def version_key(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split(".")))


class WindowsUpdate:
    def __init__(self, version: str, origin: str, repository: str):
        if not re.fullmatch(WINDOWS_VERSION, version) or not GITHUB_REPOSITORY.fullmatch(repository):
            raise ValueError("Windows 更新版本或发布仓库配置无效。")
        parsed = urlsplit(origin)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.port not in (None, 443) or origin != f"https://{parsed.netloc}"):
            raise ValueError("Windows 更新站点必须是 HTTPS 来源。")
        self.version = version
        self._origin = origin
        self._repository = repository
        self._opener = build_opener(NoRedirects())

    @classmethod
    def from_file(cls, path: Path):
        return cls(**json.loads(path.read_text(encoding="utf-8-sig")))

    def check(self) -> dict:
        request = Request(f"{self._origin}/api/windows/release", headers={"Accept": "application/json"})
        with self._opener.open(request, timeout=7) as response:
            body = response.read(1025)
        if len(body) > 1024:
            raise ValueError("Windows 更新信息过大。")
        release = json.loads(body)
        if not isinstance(release, dict) or "version" not in release:
            raise ValueError("Windows 更新信息无效。")
        latest = release["version"]
        if latest is None:
            return {"status": "unpublished"}
        if not isinstance(latest, str) or not re.fullmatch(WINDOWS_VERSION, latest):
            raise ValueError("Windows 更新版本无效。")
        if version_key(latest) <= version_key(self.version):
            return {"status": "current"}
        return {
            "status": "available",
            "version": latest,
            "downloadUrl": (
                f"https://github.com/{self._repository}/releases/download/{WINDOWS_RELEASE_TAG}/"
                f"LifeOS-Windows-x64-{latest}-Setup.exe"
            ),
        }
