from io import BytesIO
import json
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError

from backend.windows_updates import WINDOWS_RELEASE_TAG, WindowsUpdate
from cloud.github_releases import ReleaseError
from cloud.windows_updates import WindowsReleaseProvider


ORIGIN = "https://lifeos.example.test"
REPOSITORY = "owner/private"


class WindowsReleaseProviderTests(unittest.TestCase):
    def setUp(self):
        self.provider = WindowsReleaseProvider(REPOSITORY, "test-token")
        self.provider._opener = Mock()

    def asset(self, version, **metadata):
        return {
            "name": f"LifeOS-Windows-x64-{version}-Setup.exe",
            "size": 2048,
            "state": "uploaded",
            **metadata,
        }

    def test_picks_highest_uploaded_windows_version_from_the_dedicated_release(self):
        release = {
            "tag_name": WINDOWS_RELEASE_TAG, "draft": False, "prerelease": False,
            "assets": [
                self.asset("2.0.0", state="starter"), self.asset("1.9.2"),
                self.asset("1.10.0"), self.asset("1.11.0", size=0),
                self.asset("22.0.0", name="LifeOS-Android.apk"),
            ],
        }
        self.provider._opener.open.return_value = BytesIO(json.dumps(release).encode())
        self.assertEqual(self.provider.latest_version(), "1.10.0")
        request = self.provider._opener.open.call_args.args[0]
        self.assertEqual(request.full_url, f"https://api.github.com/repos/{REPOSITORY}/releases/tags/{WINDOWS_RELEASE_TAG}")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")

    def test_missing_release_is_unpublished_and_server_errors_are_retryable(self):
        self.provider._opener.open.side_effect = HTTPError("", 404, "Not Found", {}, None)
        self.assertIsNone(self.provider.latest_version())
        self.provider._opener.open.side_effect = HTTPError("", 503, "Unavailable", {}, None)
        with self.assertRaises(ReleaseError):
            self.provider.latest_version()


class WindowsUpdateTests(unittest.TestCase):
    def setUp(self):
        self.updates = WindowsUpdate("1.9.1", ORIGIN, REPOSITORY)
        self.updates._opener = Mock()

    def check(self, payload):
        self.updates._opener.open.return_value = BytesIO(json.dumps(payload).encode())
        return self.updates.check()

    def test_compares_numeric_versions_and_constructs_only_the_official_download(self):
        self.assertEqual(self.check({"version": "1.9.1"}), {"status": "current"})
        self.assertEqual(self.check({"version": "1.8.3"}), {"status": "current"})
        self.assertEqual(self.check({"version": None}), {"status": "unpublished"})
        self.assertEqual(self.check({"version": "1.10.0", "downloadUrl": "https://other.example.test"}), {
            "status": "available",
            "version": "1.10.0",
            "downloadUrl": f"https://github.com/{REPOSITORY}/releases/download/{WINDOWS_RELEASE_TAG}/"
                           "LifeOS-Windows-x64-1.10.0-Setup.exe",
        })
        request = self.updates._opener.open.call_args.args[0]
        self.assertEqual(request.full_url, f"{ORIGIN}/api/windows/release")
        self.assertIsNone(request.get_header("Authorization"))

    def test_rejects_invalid_versions_and_origins(self):
        for metadata in ({}, {"version": True}, {"version": "v1.10.0"}, {"version": "1.10.0/extra"}):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                self.check(metadata)
        for origin in ("http://lifeos.example.test", ORIGIN + "/api", "https://user@lifeos.example.test"):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                WindowsUpdate("1.9.1", origin, REPOSITORY)
