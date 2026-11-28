from __future__ import annotations

import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


APK_NAME = "LifeOS-Android.apk"
MAX_APK_BYTES = 100 * 1024 * 1024
RELEASE_TAG = re.compile(r"lifeos-android-v(?P<version>\d+\.\d+\.\d+)-(?P<code>[1-9]\d*)\Z")
SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
DOWNLOAD_HOSTS = {"release-assets.githubusercontent.com"}


class AndroidReleaseError(Exception):
    pass


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class AndroidReleaseProvider:
    def __init__(self, repository: str, token: str):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("LIFEOS_ANDROID_GITHUB_REPOSITORY 必须是 owner/repository。")
        if not token.strip():
            raise ValueError("LIFEOS_ANDROID_RELEASE_TOKEN 不能为空。")
        self._repository = repository
        self._token = token
        self._opener = build_opener(NoRedirects())

    def latest(self, *, include_download_url: bool = False) -> dict:
        release = self._request_json(
            f"https://api.github.com/repos/{self._repository}/releases/latest"
        )
        tag = release.get("tag_name") if isinstance(release, dict) else None
        match = RELEASE_TAG.fullmatch(tag) if isinstance(tag, str) else None
        if not match or release.get("draft") or release.get("prerelease"):
            raise AndroidReleaseError("没有可用的正式 Android 更新。")

        assets = release.get("assets")
        asset = next(
            (
                item for item in assets
                if isinstance(item, dict)
                and (item.get("name") == APK_NAME or item.get("label") == APK_NAME)
            ),
            None,
        ) if isinstance(assets, list) else None
        if not isinstance(asset, dict) or asset.get("state") != "uploaded":
            raise AndroidReleaseError("最新 Android 版本没有可下载的安装包。")
        size = asset.get("size")
        digest = asset.get("digest")
        asset_url = asset.get("url")
        expected_asset_url = f"https://api.github.com/repos/{self._repository}/releases/assets/"
        if (not isinstance(size, int) or not 1 <= size <= MAX_APK_BYTES
                or not isinstance(digest, str) or not SHA256.fullmatch(digest)
                or not isinstance(asset_url, str) or not asset_url.startswith(expected_asset_url)
                or not asset_url[len(expected_asset_url):].isdigit()):
            raise AndroidReleaseError("Android 安装包信息无效。")

        result = {
            "version": match["version"],
            "versionCode": int(match["code"]),
            "size": size,
            "sha256": digest.removeprefix("sha256:"),
        }
        if include_download_url:
            result["downloadUrl"] = self._download_url(asset_url)
        return result

    def _headers(self, accept: str) -> dict[str, str]:
        return {
            "Accept": accept,
            "Authorization": f"Bearer {self._token}",
            "User-Agent": "LifeOS-Android-Updater",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _request_json(self, url: str) -> dict:
        request = Request(url, headers=self._headers("application/vnd.github+json"))
        try:
            with self._opener.open(request, timeout=10) as response:
                body = response.read(1024 * 1024 + 1)
        except (OSError, HTTPError, URLError) as error:
            raise AndroidReleaseError("无法读取 Android 更新信息。") from error
        if len(body) > 1024 * 1024:
            raise AndroidReleaseError("Android 更新信息过大。")
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            raise AndroidReleaseError("Android 更新信息格式无效。") from None
        if not isinstance(payload, dict):
            raise AndroidReleaseError("Android 更新信息格式无效。")
        return payload

    def _download_url(self, asset_url: str) -> str:
        request = Request(asset_url, headers=self._headers("application/octet-stream"))
        try:
            response = self._opener.open(request, timeout=10)
        except HTTPError as error:
            response = error
        except (OSError, URLError) as error:
            raise AndroidReleaseError("无法准备 Android 安装包下载。") from error

        with response:
            if response.code not in (301, 302, 303, 307, 308):
                raise AndroidReleaseError("GitHub 未返回安全的安装包下载地址。")
            location = response.headers.get("Location")

        parsed = urlsplit(location or "")
        if (parsed.scheme != "https" or parsed.hostname not in DOWNLOAD_HOSTS
                or parsed.username is not None or parsed.password is not None
                or parsed.port not in (None, 443) or not parsed.path.startswith("/")):
            raise AndroidReleaseError("Android 安装包下载地址无效。")
        return location
