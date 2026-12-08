from hashlib import sha256
from http.cookies import SimpleCookie
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from cloud.auth import (
    COOKIE_NAME, DEVICE_PATH, DEVICE_SESSION_SECONDS, LOGIN_PATH, LOGOUT_PATH, SESSION_PATH, SESSION_SECONDS, CloudAuth,
)


SUPABASE_URL = "https://example.supabase.co"
TOKEN_URL = f"{SUPABASE_URL}/auth/v1/token?grant_type=password"
OWNER = "51cf8b17-6d80-4677-a859-485be430eef4"
OTHER_USER = "f5b64a3d-b251-4803-a18e-6afbc5292fac"
PUBLISHABLE_KEY = "sb_publishable_test_value"
SESSION_SECRET = "a" * 32
CREDENTIALS = {"email": "owner@example.test", "password": "example password"}
JSON_HEADERS = {"content-type": "application/json; charset=UTF-8"}
DEVICE_KEY = "A" * 43
DEVICE_KEY_HASH = sha256(DEVICE_KEY.encode("ascii")).hexdigest()


def provider_reply(user_id):
    return BytesIO(json.dumps({
        "user": {"id": user_id}, "access_token": "provider access token", "refresh_token": "provider refresh token",
    }).encode())


class CloudAuthTests(unittest.TestCase):
    def setUp(self):
        self.auth = CloudAuth(SUPABASE_URL, PUBLISHABLE_KEY, OWNER, SESSION_SECRET)

    def login(self):
        return self.auth.handle("POST", LOGIN_PATH, JSON_HEADERS, json.dumps(CREDENTIALS).encode())

    def owner_cookie(self):
        with patch.object(self.auth._opener, "open", return_value=provider_reply(OWNER)):
            _, _, headers = self.login()
        return dict(headers)["Set-Cookie"].partition(";")[0]

    def test_session_requires_a_cookie_and_auth_routes_require_expected_methods(self):
        self.assertIsNone(self.auth.handle("GET", "/api/actions", {}, b""))
        self.assertIsNone(self.auth.owner({}))
        status, payload, headers = self.auth.handle("GET", SESSION_PATH, {}, b"")
        self.assertEqual((status, payload), (401, {"authenticated": False}))
        self.assertEqual(dict(headers)["Cache-Control"], "no-store")
        for path, method, allowed in ((LOGIN_PATH, "GET", "POST"), (LOGOUT_PATH, "GET", "POST"),
                                      (SESSION_PATH, "POST", "GET")):
            with self.subTest(path=path):
                status, _, headers = self.auth.handle(method, path, {}, b"")
                self.assertEqual(status, 405)
                self.assertEqual(dict(headers)["Allow"], allowed)

    def test_owner_password_exchange_sets_private_cookie_without_provider_credentials(self):
        with patch.object(self.auth._opener, "open", return_value=provider_reply(OWNER)) as exchange:
            status, payload, headers = self.login()
        self.assertEqual((status, payload), (200, {"authenticated": True}))
        self.assertEqual(dict(headers)["Cache-Control"], "no-store")
        request = exchange.call_args.args[0]
        self.assertEqual((request.method, request.full_url), ("POST", TOKEN_URL))
        self.assertEqual(request.get_header("Apikey"), PUBLISHABLE_KEY)
        self.assertEqual(json.loads(request.data), CREDENTIALS)

        cookie_header = dict(headers)["Set-Cookie"]
        cookie = SimpleCookie(cookie_header)[COOKIE_NAME]
        self.assertEqual(cookie["path"], "/")
        self.assertEqual(cookie["domain"], "")
        self.assertEqual(cookie["samesite"], "Strict")
        self.assertEqual(cookie["max-age"], str(SESSION_SECONDS))
        self.assertTrue(cookie["secure"])
        self.assertTrue(cookie["httponly"])
        self.assertNotIn("provider", cookie_header)
        authenticated = {"cookie": f"unrelated=test; {COOKIE_NAME}={cookie.value}"}
        self.assertEqual(self.auth.owner(authenticated), OWNER)
        self.assertEqual(self.auth.handle("GET", SESSION_PATH, authenticated, b"")[:2], (200, {"authenticated": True}))

    def test_incorrect_password_and_another_user_receive_same_denial(self):
        error = HTTPError(TOKEN_URL, 400, "private provider details", {}, BytesIO(b"provider error payload"))
        with patch.object(self.auth._opener, "open", side_effect=error):
            failed_login = self.login()
        with patch.object(self.auth._opener, "open", return_value=provider_reply(OTHER_USER)):
            wrong_owner = self.login()
        self.assertEqual(wrong_owner, failed_login)
        status, payload, headers = wrong_owner
        self.assertEqual(status, 401)
        self.assertNotIn("private provider details", str(payload))
        self.assertNotIn("Set-Cookie", dict(headers))

    def test_bad_login_input_is_rejected_before_contacting_supabase(self):
        cases = (
            (b"[]", JSON_HEADERS, 400),
            (b"{", JSON_HEADERS, 400),
            (b'{"email": "test@example.test", "password": 123}', JSON_HEADERS, 400),
            (b"{}", {}, 415),
            (b"x" * 8193, JSON_HEADERS, 413),
        )
        with patch.object(self.auth._opener, "open") as exchange:
            for body, headers, expected_status in cases:
                with self.subTest(expected_status=expected_status):
                    self.assertEqual(self.auth.handle("POST", LOGIN_PATH, headers, body)[0], expected_status)
        exchange.assert_not_called()

    def test_a_cookie_survives_new_auth_instances_but_rejects_tamper_duplicates_and_expiry(self):
        with patch("cloud.auth.time", return_value=100):
            cookie = self.owner_cookie()
            another_instance = CloudAuth(SUPABASE_URL, PUBLISHABLE_KEY, OWNER, SESSION_SECRET)
            self.assertEqual(another_instance.owner({"cookie": cookie}), OWNER)
            tampered = cookie[:-1] + ("A" if cookie[-1] != "A" else "B")
            for invalid_cookie in (tampered, f"{cookie}; {cookie}", "__Host-LifeOSSession=v1.crap"):
                with self.subTest(invalid_cookie=invalid_cookie):
                    self.assertIsNone(another_instance.owner({"cookie": invalid_cookie}))
            rotated = CloudAuth(SUPABASE_URL, PUBLISHABLE_KEY, OWNER, "b" * 32)
            new_owner = CloudAuth(SUPABASE_URL, PUBLISHABLE_KEY, OTHER_USER, SESSION_SECRET)
            self.assertIsNone(rotated.owner({"cookie": cookie}))
            self.assertIsNone(new_owner.owner({"cookie": cookie}))
        with patch("cloud.auth.time", return_value=100 + SESSION_SECONDS):
            self.assertIsNone(another_instance.owner({"cookie": cookie}))

    def test_logout_expires_the_browser_cookie(self):
        cookie = self.owner_cookie()
        status, payload, headers = self.auth.handle("POST", LOGOUT_PATH, {"cookie": cookie}, b"")
        self.assertEqual((status, payload), (200, {"authenticated": False}))
        expired = SimpleCookie(dict(headers)["Set-Cookie"])[COOKIE_NAME]
        self.assertEqual((expired.value, expired["max-age"], expired["path"]), ("", "0", "/"))
        self.assertTrue(expired["secure"])
        self.assertTrue(expired["httponly"])
        self.assertIsNone(self.auth.owner({"cookie": f"{COOKIE_NAME}="}))

    def test_device_access_replaces_password_exchange_and_requires_the_configured_key(self):
        auth = CloudAuth("", "", OWNER, SESSION_SECRET, device_key_hash=DEVICE_KEY_HASH)
        status, payload, _ = auth.handle("GET", SESSION_PATH, {}, b"")
        self.assertEqual((status, payload), (401, {"authenticated": False, "deviceAccess": True}))
        self.assertIsNone(auth.handle("POST", LOGIN_PATH, JSON_HEADERS, json.dumps(CREDENTIALS).encode()))
        self.assertIsNone(self.auth.handle("POST", DEVICE_PATH, JSON_HEADERS, b"{}"))
        self.assertIsNone(auth.owner({"cookie": self.owner_cookie()}))
        with self.assertRaises(ValueError):
            CloudAuth("", "", OWNER, SESSION_SECRET, device_key_hash="")

        with patch("cloud.auth.build_opener") as provider:
            auth = CloudAuth("", "", OWNER, SESSION_SECRET, device_key_hash=DEVICE_KEY_HASH)
            for wrong_key in (None, "", "b" * 43, "é" * 43, DEVICE_KEY + "x"):
                status, _, headers = auth.handle("POST", DEVICE_PATH, JSON_HEADERS, json.dumps({"key": wrong_key}).encode())
                self.assertEqual(status, 401)
                self.assertNotIn("Set-Cookie", dict(headers))
            status, payload, _ = auth.handle("POST", DEVICE_PATH, JSON_HEADERS, json.dumps({"key": DEVICE_KEY}).encode())
            self.assertEqual((status, payload), (200, {"authenticated": True}))
        provider.assert_not_called()

    def test_device_cookie_persists_renews_and_stops_working_when_the_key_changes(self):
        auth = CloudAuth("", "", OWNER, SESSION_SECRET, device_key_hash=DEVICE_KEY_HASH)
        authorized_at = 200_000
        with patch("cloud.auth.time", return_value=authorized_at):
            _, _, headers = auth.handle("POST", DEVICE_PATH, JSON_HEADERS, json.dumps({"key": DEVICE_KEY}).encode())
        cookie = SimpleCookie(dict(headers)["Set-Cookie"])[COOKIE_NAME]
        self.assertEqual((cookie["path"], cookie["samesite"], cookie["max-age"]), ("/", "Strict", str(DEVICE_SESSION_SECONDS)))
        self.assertTrue(cookie["secure"])
        self.assertTrue(cookie["httponly"])
        self.assertNotIn(DEVICE_KEY, cookie.value)

        later = CloudAuth("", "", OWNER, SESSION_SECRET, device_key_hash=DEVICE_KEY_HASH)
        rotated = CloudAuth("", "", OWNER, SESSION_SECRET, device_key_hash="b" * 64)
        request = {"cookie": f"{COOKIE_NAME}={cookie.value}"}
        with patch("cloud.auth.time", return_value=authorized_at + 24 * 60 * 60):
            self.assertEqual(later.owner(request), OWNER)
            self.assertIsNone(rotated.owner(request))
            self.assertIsNone(self.auth.owner(request))
            status, data, headers = later.handle("GET", SESSION_PATH, request, b"")
            self.assertEqual((status, data), (200, {"authenticated": True, "deviceAccess": True}))
            self.assertNotIn("Set-Cookie", dict(headers))

        with patch("cloud.auth.time", return_value=authorized_at + DEVICE_SESSION_SECONDS - 1):
            status, _, headers = later.handle("GET", SESSION_PATH, request, b"")
            self.assertEqual(status, 200)
            renewed = SimpleCookie(dict(headers)["Set-Cookie"])[COOKIE_NAME]
            self.assertEqual(renewed["max-age"], str(DEVICE_SESSION_SECONDS))
            self.assertNotEqual(renewed.value, cookie.value)
        with patch("cloud.auth.time", return_value=authorized_at + DEVICE_SESSION_SECONDS):
            self.assertIsNone(later.owner(request))
            self.assertEqual(later.owner({"cookie": f"{COOKIE_NAME}={renewed.value}"}), OWNER)

    def test_custom_device_code_can_be_shorter_than_a_generated_code(self):
        key = "SampleCode-42"
        auth = CloudAuth("", "", OWNER, SESSION_SECRET, device_key_hash=sha256(key.encode("ascii")).hexdigest())
        body = json.dumps({"key": key}).encode()
        status, payload, headers = auth.handle("POST", DEVICE_PATH, JSON_HEADERS, body)
        self.assertEqual((status, payload), (200, {"authenticated": True}))
        cookie = dict(headers)["Set-Cookie"].partition(";")[0]
        self.assertEqual(auth.owner({"cookie": cookie}), OWNER)
        for invalid in (DEVICE_KEY, key.lower(), "a" * 11):
            self.assertEqual(auth.handle("POST", DEVICE_PATH, JSON_HEADERS, json.dumps({"key": invalid}).encode())[0], 401)
