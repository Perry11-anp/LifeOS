from http.cookies import SimpleCookie
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from cloud.auth import COOKIE_NAME, LOGIN_PATH, LOGOUT_PATH, SESSION_PATH, SESSION_SECONDS, CloudAuth


SUPABASE_URL = "https://example.supabase.co"
TOKEN_URL = f"{SUPABASE_URL}/auth/v1/token?grant_type=password"
OWNER = "51cf8b17-6d80-4677-a859-485be430eef4"
OTHER_USER = "f5b64a3d-b251-4803-a18e-6afbc5292fac"
PUBLISHABLE_KEY = "sb_publishable_test_value"
SESSION_SECRET = "a" * 32
CREDENTIALS = {"email": "owner@example.test", "password": "example password"}
JSON_HEADERS = {"content-type": "application/json; charset=UTF-8"}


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
