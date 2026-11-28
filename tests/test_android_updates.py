from email.message import Message
from http.client import HTTPResponse
from io import BytesIO
import json
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError

from cloud.android_updates import AndroidReleaseError, AndroidReleaseProvider


REPOSITORY = "private/lifeos"
TOKEN = "test-token"
TAG = "lifeos-android-v1.2.3-42"
ASSET_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/assets/123"
SIGNED_URL = "https://release-assets.githubusercontent.com/assets/lifeos.apk?token=temporary"
DIGEST = "sha256:" + "a" * 64


class FakeResponse:
    def __init__(self, payload, *, code=200, headers=None):
        self.code = code
        self.headers = headers or Message()
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def read(self, limit=-1):
        return self._payload[:limit]


def release_payload(**changes):
    payload = {
        "tag_name": TAG,
        "draft": False,
        "prerelease": False,
        "assets": [{
            "name": "LifeOS-Android.apk",
            "state": "uploaded",
            "size": 2048,
            "digest": DIGEST,
            "url": ASSET_URL,
        }],
    }
    payload.update(changes)
    return json.dumps(payload).encode()


class AndroidReleaseProviderTests(unittest.TestCase):
    def setUp(self):
        self.provider = AndroidReleaseProvider(REPOSITORY, TOKEN)
        self.provider._opener = Mock()
        self.provider._opener.open.return_value = FakeResponse(release_payload())

    def test_reads_latest_signed_release_metadata(self):
        result = self.provider.latest()

        self.assertEqual(result, {
            "version": "1.2.3",
            "versionCode": 42,
            "size": 2048,
            "sha256": "a" * 64,
        })
        request = self.provider._opener.open.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), f"Bearer {TOKEN}")
        self.assertEqual(request.full_url, f"https://api.github.com/repos/{REPOSITORY}/releases/latest")

    def test_accepts_canonical_release_label_when_asset_filename_differs(self):
        self.provider._opener.open.return_value = FakeResponse(release_payload(assets=[{
            "name": "app-release.apk",
            "label": "LifeOS-Android.apk",
            "state": "uploaded",
            "size": 2048,
            "digest": DIGEST,
            "url": ASSET_URL,
        }]))

        self.assertEqual(self.provider.latest()["versionCode"], 42)

    def test_returns_only_allowlisted_temporary_asset_url(self):
        headers = Message()
        headers["Location"] = SIGNED_URL
        self.provider._opener.open.side_effect = [
            FakeResponse(release_payload()),
            HTTPError(ASSET_URL, 302, "Found", headers, BytesIO()),
        ]

        self.assertEqual(self.provider.latest(include_download_url=True)["downloadUrl"], SIGNED_URL)
        request = self.provider._opener.open.call_args_list[1].args[0]
        self.assertEqual(request.get_header("Accept"), "application/octet-stream")
        self.assertEqual(request.get_header("Authorization"), f"Bearer {TOKEN}")

    def test_rejects_invalid_release_metadata_and_download_hosts(self):
        for payload in (
            release_payload(tag_name="unrelated-tag"),
            release_payload(assets=[]),
        ):
            with self.subTest(payload=payload):
                self.provider._opener.open.return_value = FakeResponse(payload)
                with self.assertRaises(AndroidReleaseError):
                    self.provider.latest()

        headers = Message()
        headers["Location"] = "https://attacker.example/lifeos.apk"
        self.provider._opener.open.side_effect = [
            FakeResponse(release_payload()),
            HTTPError(ASSET_URL, 302, "Found", headers, BytesIO()),
        ]
        with self.assertRaises(AndroidReleaseError):
            self.provider.latest(include_download_url=True)

    def test_repository_name_is_validated(self):
        for repository in ("", "owner/repo?query=1", "https://github.com/owner/repo", "owner/repo/path"):
            with self.subTest(repository=repository), self.assertRaises(ValueError):
                AndroidReleaseProvider(repository, TOKEN)

    def test_rejects_malformed_assets_and_untrusted_asset_api_urls(self):
        invalid_assets = [
            {"size": 2048, "digest": DIGEST, "url": ASSET_URL},
            {"name": "app-release.apk", "label": "unrelated.apk", "state": "uploaded",
             "size": 2048, "digest": DIGEST, "url": ASSET_URL},
            {"name": "LifeOS-Android.apk", "state": "uploaded", "size": 0,
             "digest": DIGEST, "url": ASSET_URL},
            {"name": "LifeOS-Android.apk", "state": "uploaded", "size": 2048,
             "digest": "not-a-digest", "url": ASSET_URL},
            {"name": "LifeOS-Android.apk", "state": "uploaded", "size": 2048,
             "digest": DIGEST, "url": "https://attacker.example/assets/123"},
        ]
        for asset in invalid_assets:
            with self.subTest(asset=asset):
                self.provider._opener.open.return_value = FakeResponse(
                    release_payload(assets=[asset])
                )
                with self.assertRaises(AndroidReleaseError):
                    self.provider.latest()


if __name__ == "__main__":
    unittest.main()
