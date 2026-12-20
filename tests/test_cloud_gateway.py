from base64 import b64decode, b64encode
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app import app
from backend.database import initialize_database
from cloud.auth import DEVICE_PATH, LOGIN_PATH, LOGOUT_PATH, SESSION_PATH, CloudAuth
from cloud.gateway import CHUNK_BYTES, configuration


ORIGIN = "https://lifeos.example.test"
OWNER = "51cf8b17-6d80-4677-a859-485be430eef4"
PUBLIC_OWNER = "94b4f184-4e12-4870-81dc-2b7bcd75316d"
ROOT = Path(__file__).resolve().parents[1]
PNG = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWU0AAAAASUVORK5CYII=")


class CloudConfigurationTest(unittest.TestCase):
    def test_public_mode_rejects_the_private_owner_and_needs_no_login_provider(self):
        configuration.cache_clear()
        self.addCleanup(configuration.cache_clear)
        with patch.dict(os.environ, {
            "LIFEOS_ORIGIN": ORIGIN,
            "LIFEOS_SESSION_SECRET": "s" * 32,
            "LIFEOS_DATABASE_URL": "unused-dsn",
            "LIFEOS_OWNER_ID": OWNER,
            "LIFEOS_PUBLIC_OWNER_ID": OWNER.upper(),
        }, clear=True):
            with self.assertRaisesRegex(ValueError, "must differ"):
                configuration()
            os.environ["LIFEOS_PUBLIC_OWNER_ID"] = PUBLIC_OWNER
            config = configuration()
            self.assertEqual(config.public_owner, PUBLIC_OWNER)
            self.assertIsNone(config.auth)

    def test_vercel_caches_hashed_assets_but_never_the_entry_points(self):
        rules = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))["headers"]

        def headers(path):
            return {header["key"]: header["value"]
                    for rule in rules if re.fullmatch(rule["source"], path) for header in rule["headers"]}

        # Every build gives its scripts and styles new names, so a cached copy never goes stale.
        self.assertEqual(headers("/assets/index-CUZtY0VU.js")["Cache-Control"], "public, max-age=31536000, immutable")
        for path in ("/", "/index.html", "/version.json"):
            with self.subTest(path=path):
                self.assertEqual(headers(path)["Cache-Control"], "no-store")
                self.assertIn("Content-Security-Policy", headers(path))


class CloudGatewayTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.databases = {owner: initialize_database(Path(temporary.name) / owner) for owner in (OWNER, PUBLIC_OWNER)}
        self.uploads = {}
        self.downloads = {}
        self.config = SimpleNamespace(
            origin=ORIGIN,
            public_owner=None,
            auth=SimpleNamespace(owner=lambda headers: OWNER if headers.get("cookie") == "session=test" else None),
            android_release=None,
            windows_release=None,
            snapshots=SimpleNamespace(workspace=self.workspace),
            transfers=SimpleNamespace(put_upload=self.put_part, take_upload=self.take_upload,
                                      stage_download=self.stage_download, get_download=self.get_download,
                                      release_download=self.release_download),
            backup_key=b"test-only-confirmation-key",
            time_zone=ZoneInfo("Asia/Shanghai"),
        )
        configuration = patch("cloud.gateway.configuration", return_value=self.config)
        configuration.start()
        self.addCleanup(configuration.stop)
        self.client = TestClient(app, base_url=ORIGIN)
        self.client.cookies.set("session", "test")
        self.addCleanup(self.client.close)

    @contextmanager
    def workspace(self, owner, *, write):
        yield SimpleNamespace(path=self.databases[owner], save=lambda: self.assertTrue(write))

    def put_part(self, owner, transfer, index, body):
        self.uploads[owner, transfer, index] = body

    def take_upload(self, owner, transfer, parts, output):
        for index in range(parts):
            output.write(self.uploads.pop((owner, transfer, index)))
        return output.tell()

    def stage_download(self, owner, body):
        identity = str(uuid4())
        parts = 0
        while part := body.read(CHUNK_BYTES):
            self.downloads[owner, identity, parts] = part
            parts += 1
        return identity, parts

    def get_download(self, owner, transfer, index):
        return self.downloads.get((owner, transfer, index))

    def release_download(self, owner, transfer):
        self.downloads = {key: content for key, content in self.downloads.items() if key[:2] != (owner, transfer)}

    def test_shared_api_requires_login_and_exact_write_origin(self):
        client = TestClient(app, base_url=ORIGIN)
        self.addCleanup(client.close)
        self.assertEqual(client.get("/api/actions").status_code, 401)
        for origin in (None, "https://other.example.test"):
            headers = {} if origin is None else {"Origin": origin}
            with self.subTest(origin=origin):
                self.assertEqual(self.client.post("/api/actions", json={"title": "blocked"}, headers=headers).status_code, 403)
        result = self.client.post("/api/actions", json={"title": "手机和电脑共用"}, headers={"Origin": ORIGIN})
        self.assertEqual(result.status_code, 201, result.text)
        saved = self.client.get("/api/actions", params={"date": result.json()["date"]}).json()["actions"]
        self.assertEqual(saved, [result.json()])

    def test_device_authorization_reopens_the_same_owner_database_without_password(self):
        origin = {"Origin": ORIGIN}
        created = self.client.post("/api/actions", json={"title": "原来的云端事项"}, headers=origin)
        self.assertEqual(created.status_code, 201, created.text)
        day_path = f"/api/actions?date={created.json()['date']}"
        key = "A" * 43
        self.config.auth = CloudAuth("", "", OWNER, "s" * 32, device_key_hash=sha256(key.encode()).hexdigest())
        with TestClient(app, base_url=ORIGIN) as device:
            self.assertEqual(device.get(SESSION_PATH).json(), {"authenticated": False, "deviceAccess": True})
            self.assertEqual(device.get(day_path).status_code, 401)
            self.assertEqual(device.get("/api/backup").status_code, 401)
            self.assertEqual(device.post(DEVICE_PATH, json={"key": key}).status_code, 403)
            self.assertEqual(device.post(DEVICE_PATH, json={"key": "b" * 43}, headers=origin).status_code, 401)
            self.assertEqual(device.post(LOGIN_PATH, json={}, headers=origin).status_code, 404)
            self.assertEqual(device.post(DEVICE_PATH, json={"key": key}, headers=origin).status_code, 200)
            self.assertEqual(device.get(SESSION_PATH).json(), {"authenticated": True, "deviceAccess": True})
            self.assertEqual(device.get(day_path).json()["actions"], [created.json()])
            self.assertEqual(device.post(LOGOUT_PATH, headers=origin).status_code, 200)
            self.assertEqual(device.get(day_path).status_code, 401)

    def test_public_visitors_share_only_the_new_workspace_with_or_without_an_old_cookie(self):
        origin = {"Origin": ORIGIN}
        private = self.client.post("/api/actions", json={"title": "旧的私有事项"}, headers=origin)
        self.assertEqual(private.status_code, 201, private.text)
        private_backup = self.client.get("/api/backup").content
        day_path = f"/api/actions?date={private.json()['date']}"
        private_auth = self.config.auth
        self.config.public_owner = PUBLIC_OWNER
        self.config.auth = None
        with TestClient(app, base_url=ORIGIN) as visitor:
            self.assertEqual(visitor.get(SESSION_PATH).status_code, 404)
            self.assertEqual(visitor.post(DEVICE_PATH, json={}, headers=origin).status_code, 404)
            self.assertEqual(visitor.get("/api/android/release?download=1").status_code, 404)
            self.assertEqual(visitor.get(day_path).json()["actions"], [])
            self.assertEqual(self.client.get(day_path).json()["actions"], [])
            self.assertNotEqual(visitor.get("/api/backup").content, private_backup)
            self.assertEqual(visitor.post("/api/actions", json={"title": "来源错误"}).status_code, 403)

            created = visitor.post("/api/actions", json={"title": "公开事项"}, headers=origin)
            self.assertEqual(created.status_code, 201, created.text)
            self.assertEqual(self.client.get(day_path).json()["actions"], [created.json()])
            self.assertEqual(visitor.delete(f"/api/actions/{created.json()['id']}", headers=origin).status_code, 200)
            self.assertEqual(self.client.get(day_path).json()["actions"], [])

        self.config.public_owner = None
        self.config.auth = private_auth
        self.assertEqual(self.client.get(day_path).json()["actions"], [private.json()])

    def test_large_image_uses_chunks_in_both_directions(self):
        origin = {"Origin": ORIGIN}
        hobby = self.client.post("/api/hobbies", json={"name": "摄影"}, headers=origin)
        self.assertEqual(hobby.status_code, 201, hobby.text)
        image = PNG + b"\0" * CHUNK_BYTES
        body = json.dumps({"hobbyId": hobby.json()["id"], "name": "作品", "kind": "work", "date": "2026-11-26",
                           "image": {"name": "example.png", "data": b64encode(image).decode()}}).encode()
        self.assertEqual(self.client.post("/api/hobby-entries", content=body, headers=origin).status_code, 413)
        transfer = str(uuid4())
        parts = 0
        for start in range(0, len(body), CHUNK_BYTES):
            upload = self.client.put(f"/api/_transfers/{transfer}/{parts}", content=body[start:start + CHUNK_BYTES], headers=origin)
            self.assertEqual(upload.status_code, 204, upload.text)
            parts += 1
        created = self.client.post("/api/hobby-entries", headers={
            **origin, "Content-Type": "application/json", "X-LifeOS-Upload": f"{transfer}/{parts}",
        })
        self.assertEqual(created.status_code, 201, created.text)
        self.assertFalse(self.uploads)
        manifest = self.client.get(f"/api/attachments/{created.json()['attachmentId']}")
        self.assertEqual(manifest.headers["X-LifeOS-Download"], "chunked")
        data = manifest.json()
        self.assertEqual(data["mediaType"], "image/png")
        downloaded = []
        for index in range(data["parts"]):
            part = self.client.get(f"/api/_transfers/{data['transferId']}/{index}")
            self.assertEqual(part.status_code, 200)
            downloaded.append(part.content)
        self.assertEqual(b"".join(downloaded), image)
        first = f"/api/_transfers/{data['transferId']}/0"
        self.assertEqual(self.client.delete(first).status_code, 403)
        self.assertEqual(self.client.delete(first, headers=origin).status_code, 204)
        self.assertEqual(self.client.get(first).status_code, 404)

    def test_android_only_download_start_is_small_and_full_backup_still_downloads(self):
        trigger = self.client.get("/api/backup?native=1")
        self.assertEqual(trigger.content, b"\0")
        self.assertIn(".lifeos", trigger.headers["Content-Disposition"])
        archive = self.client.get("/api/backup")
        self.assertTrue(archive.content.startswith(b"PK"))
        preview = self.client.post("/api/backup/preview", content=archive.content,
                                   headers={"Origin": ORIGIN, "Content-Type": "application/octet-stream"})
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertIn("confirmation", preview.json())
        with patch("cloud.gateway.CapturedRequest.backup_database_limit", 1024):
            rejected = self.client.post("/api/backup/preview", content=archive.content,
                                         headers={"Origin": ORIGIN, "Content-Type": "application/octet-stream"})
        self.assertEqual(rejected.status_code, 400, rejected.text)
        self.assertIn("过大", rejected.json()["error"])

    def test_windows_release_exposes_only_version_without_login(self):
        with TestClient(app, base_url=ORIGIN) as unauthenticated:
            self.assertEqual(unauthenticated.get("/api/windows/release").status_code, 503)
            self.config.windows_release = Mock()
            self.config.windows_release.latest_version.return_value = "1.2.3"
            self.assertEqual(unauthenticated.get("/api/windows/release").json(), {"version": "1.2.3"})
            self.assertEqual(unauthenticated.get("/api/health").status_code, 401)

    def test_android_release_endpoint_requires_login_and_returns_metadata(self):
        unauthenticated = TestClient(app, base_url=ORIGIN)
        self.addCleanup(unauthenticated.close)
        self.assertEqual(unauthenticated.get("/api/android/release").status_code, 401)

        provider = Mock()
        provider.latest.return_value = {"version": "1.2.3", "versionCode": 42}
        self.config.android_release = provider
        response = self.client.get("/api/android/release")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"version": "1.2.3", "versionCode": 42})
        self.assertEqual(response.headers["cache-control"], "no-store")
        provider.latest.assert_called_once_with(include_download_url=False)

    def test_android_release_download_url_is_returned_only_on_explicit_request(self):
        provider = Mock()
        provider.latest.return_value = {
            "version": "1.2.3", "versionCode": 42, "downloadUrl": "https://release-assets.githubusercontent.com/temporary",
        }
        self.config.android_release = provider

        response = self.client.get("/api/android/release?download=1")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("downloadUrl", response.json())
        provider.latest.assert_called_once_with(include_download_url=True)
        self.assertEqual(self.client.get("/api/android/release?download=0").status_code, 400)
        self.assertEqual(self.client.get("/api/android/release?download=1&download=0").status_code, 400)
