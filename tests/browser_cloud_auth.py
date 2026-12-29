from hashlib import sha256
import os
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect

from backend.server import create_server
from cloud.auth import CloudAuth
from e2e_support import isolated_browser, local_page, serving


ROOT = Path(__file__).resolve().parents[1]
DEVICE_KEY = "SampleCode-42"


class BrowserCloudAuthTest(unittest.TestCase):
    def test_authorized_device_reopens_lifeos_with_saved_records(self):
        temporary = Path(self.enterContext(TemporaryDirectory(prefix="lifeos-cloud-auth-")))
        dist = temporary / "dist"
        npm = which("npm.cmd" if os.name == "nt" else "npm")
        build = subprocess.run(
            [npm, "--prefix", "frontend", "run", "build", "--", "--outDir", str(dist), "--emptyOutDir"],
            cwd=ROOT, env=dict(os.environ, VITE_LIFEOS_CLOUD="1"),
            capture_output=True, encoding="utf-8", errors="replace", timeout=90,
        )
        self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
        server = create_server("127.0.0.1", 0, data_dir=temporary / "data", static_dir=dist)
        origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        auth = CloudAuth("", "", "51cf8b17-6d80-4677-a859-485be430eef4", "s" * 32,
                         device_key_hash=sha256(DEVICE_KEY.encode()).hexdigest())
        authorization_attempts = []

        def auth_route(route):
            request = route.request
            path = urlsplit(request.url).path
            if request.method == "POST" and path.endswith("/device"):
                authorization_attempts.append(path)
            result = auth.handle(request.method, path, request.all_headers(), request.post_data_buffer or b"")
            status, payload, headers = result
            route.fulfill(status=status, json=payload, headers=dict(headers))

        def open_lifeos(**options):
            page, external = local_page(browser, origin, **options)
            self.addCleanup(self.assertEqual, external, [])
            self.addCleanup(page.context.close)
            page.route(f"{origin}/api/auth/**", auth_route)
            self.assertEqual(page.goto(origin).status, 200)
            return page

        page = open_lifeos()
        field = page.get_by_label("设备授权码", exact=True)
        expect(field).to_be_visible()
        expect(page.get_by_label("邮箱", exact=True)).to_have_count(0)
        button = page.get_by_role("button", name="授权此设备", exact=True)
        field.fill("wrong-code-42")
        button.click()
        expect(page.get_by_role("alert")).to_have_text("设备授权码无效，请检查后重试。")
        field.fill(DEVICE_KEY)
        button.click()
        expect(page.get_by_role("heading", name="今日计划", exact=True)).to_be_visible()

        title = "授权后保存的事项"
        page.get_by_label("事项名称", exact=True).fill(title)
        page.get_by_role("button", name="添加事项", exact=True).click()
        expect(page.get_by_role("checkbox", name=f"为「{title}」标记完成")).to_be_visible()
        saved_state = page.context.storage_state()
        self.assertGreater(saved_state["cookies"][0]["expires"], 0)
        page.context.close()

        reopened = open_lifeos(storage_state=saved_state)
        expect(reopened.get_by_role("checkbox", name=f"为「{title}」标记完成")).to_be_visible()
        expect(reopened.get_by_label("设备授权码", exact=True)).to_have_count(0)
        self.assertEqual(authorization_attempts, ["/api/auth/device", "/api/auth/device"])

        revoke_label = "取消此设备授权"
        expect(reopened.get_by_role("button", name=revoke_label, exact=True)).to_have_count(0)
        desktop_navigation = reopened.get_by_role("navigation", name="主导航")
        desktop_navigation.get_by_role("link", name="数据与设置", exact=True).click()
        device_settings = reopened.get_by_role("main").get_by_role("region", name="设备授权", exact=True)
        expect(device_settings.get_by_role("button", name=revoke_label, exact=True)).to_be_visible()
        expect(reopened.get_by_role("button", name=revoke_label, exact=True)).to_have_count(1)

        mobile = open_lifeos(storage_state=saved_state, viewport={"width": 390, "height": 844},
                             is_mobile=True, has_touch=True)
        mobile.get_by_role("link", name="更多", exact=True).tap()
        more = mobile.get_by_role("navigation", name="更多功能")
        expect(more).to_be_visible()
        expect(mobile.get_by_role("button", name=revoke_label, exact=True)).to_have_count(0)
        more.get_by_role("link", name="数据与设置", exact=True).tap()
        device_settings = mobile.get_by_role("main").get_by_role("region", name="设备授权", exact=True)
        revoke = device_settings.get_by_role("button", name=revoke_label, exact=True)
        expect(revoke).to_be_visible()

        logout_url = f"{origin}/api/auth/logout"
        mobile.route(logout_url, lambda route: route.fulfill(status=503))
        drafts = "localStorage.getItem('lifeos:journal-drafts')"
        mobile.evaluate("localStorage.setItem('lifeos:journal-drafts', JSON.stringify({ '2026-11-22': {} }))")
        revoke.tap()
        expect(device_settings.get_by_role("alert")).to_have_text("取消设备授权失败，请重试。")
        self.assertIsNotNone(mobile.evaluate(drafts))
        mobile.unroute(logout_url)
        revoke.tap()
        expect(mobile.get_by_label("设备授权码", exact=True)).to_be_visible()
        self.assertIsNone(mobile.evaluate(drafts))  # What was written stays on no device that was signed out.
        mobile.reload()
        expect(mobile.get_by_label("设备授权码", exact=True)).to_be_visible()
