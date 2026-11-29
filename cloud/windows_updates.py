from urllib.error import HTTPError

from backend.windows_updates import WINDOWS_INSTALLER, WINDOWS_RELEASE_TAG, version_key

from .github_releases import GitHubReleases, ReleaseError


class WindowsReleaseProvider(GitHubReleases):
    def latest_version(self) -> str | None:
        try:
            release = self._request_json(
                f"https://api.github.com/repos/{self._repository}/releases/tags/{WINDOWS_RELEASE_TAG}"
            )
        except ReleaseError as error:
            cause = error.__cause__
            if isinstance(cause, HTTPError) and cause.code == 404:
                return None
            raise

        assets = release.get("assets")
        if (release.get("tag_name") != WINDOWS_RELEASE_TAG
                or release.get("draft") or release.get("prerelease") or not isinstance(assets, list)):
            raise ReleaseError("Windows 发布信息无效。")
        versions = []
        for asset in assets:
            if not isinstance(asset, dict) or asset.get("state") != "uploaded":
                continue
            name, size = asset.get("name"), asset.get("size")
            if isinstance(name, str) and type(size) is int and size > 0:
                match = WINDOWS_INSTALLER.fullmatch(name)
                if match:
                    versions.append(match[1])
        return max(versions, key=version_key, default=None)
