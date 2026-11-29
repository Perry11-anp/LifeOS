from __future__ import annotations

import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

from .github_releases import GitHubReleases, ReleaseError


APK_NAME = "LifeOS-Android.apk"
MAX_APK_BYTES = 100 * 1024 * 1024
RELEASE_TAG = re.compile(r"lifeos-android-v(?P<version>\d+\.\d+\.\d+)-(?P<code>[1-9]\d*)\Z")
SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
DOWNLOAD_HOSTS = {"release-assets.githubusercontent.com"}


class AndroidReleaseError(ReleaseError):
    pass


class AndroidReleaseProvider(GitHubReleases):
    error_type = AndroidReleaseError
    user_agent = "LifeOS-Android-Updater"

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
