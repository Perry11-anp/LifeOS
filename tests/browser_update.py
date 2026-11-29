from datetime import date, datetime
from io import BytesIO
import json
import os
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from urllib.parse import urlsplit
from uuid import UUID

from playwright.sync_api import expect

from backend.server import create_server
from backend.windows_updates import WindowsUpdate
from e2e_support import isolated_browser, local_page, serving


ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 11, 28)
VERSION_ROUTE = "**/version.json*"
CURRENT = "当前已是最新版本。"
AVAILABLE = "发现可用版本。"
UNAVAILABLE = "无法检查更新，请重试。"


class BrowserUpdateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_dir = Path(cls.enterClassContext(TemporaryDirectory(prefix="lifeos-update-builds-")))
        cls.first_build = build_dir / "first"
        cls.next_build = build_dir / "next"
        cls.offline_build = build_dir / "offline"
        npm = which("npm.cmd" if os.name == "nt" else "npm")
        if npm is None:
            raise RuntimeError("npm is required to build the cloud browser test fixtures")
        for destination, cloud in ((cls.first_build, "1"), (cls.next_build, "1"), (cls.offline_build, "0")):
            build = subprocess.run(
                [npm, "--prefix", "frontend", "run", "build", "--", "--outDir", str(destination), "--emptyOutDir"],
                cwd=ROOT, env=dict(os.environ, VITE_LIFEOS_CLOUD=cloud),
                capture_output=True, encoding="utf-8", errors="replace", timeout=90,
            )
            if build.returncode:
                raise RuntimeError(build.stdout + build.stderr)

    def setUp(self):
        self.browser = self.enterContext(isolated_browser())

    def open(self, *, static_dir=None, android=False, cloud=True, windows_update=None):
        profile = Path(self.enterContext(TemporaryDirectory(prefix="lifeos-update-profile-")))
        server = create_server(
            "127.0.0.1", 0, data_dir=profile, static_dir=static_dir or self.first_build, today=lambda: TODAY,
            windows_update=windows_update,
        )
        origin = self.enterContext(serving(server))
        options = {
            "viewport": {"width": 390, "height": 844},
            "is_mobile": True,
            "has_touch": True,
            "user_agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36 LifeOSAndroid/1.0.2+1",
        } if android else {}
        page, external = local_page(self.browser, origin, **options)
        self.addCleanup(self.assertEqual, external, [])
        self.addCleanup(page.context.close)
        if cloud:
            page.route(f"{origin}/api/auth/session", lambda route: route.fulfill(status=200, json={}))
            if android:
                page.route(
                    f"{origin}/api/android/release*",
                    lambda route: route.fulfill(
                        status=200, json={"version": "1.0.2", "versionCode": 1, "size": 1024,
                                          "sha256": "a" * 64},
                    ),
                )
        self.assertEqual(page.goto(origin).status, 200)
        expect(page.get_by_role("heading", name="今日计划", exact=True)).to_be_visible()
        return page, server, origin

    def open_settings(self, page, *, android=False):
        if android:
            tabs = page.get_by_role("navigation", name="底部导航")
            tabs.get_by_role("link", name="更多", exact=True).tap()
            navigation = page.get_by_role("navigation", name="更多功能")
        else:
            navigation = page.get_by_role("navigation", name="主导航")
        navigation.get_by_role("link", name="数据与设置", exact=True).click()
        expect(page.get_by_role("heading", name="数据与设置", exact=True)).to_be_visible()
        return page.get_by_role("region", name="应用更新", exact=True)

    def test_current_build_checks_without_reloading_and_network_errors_are_retryable(self):
        page, _, _ = self.open()
        section = self.open_settings(page)
        check = section.get_by_role("button", name="检查更新", exact=True)
        apply = section.get_by_role("button", name="更新并刷新", exact=True)
        page.evaluate("document.documentElement.dataset.updateTest = 'original'")

        page.route(VERSION_ROUTE, lambda route: route.abort("internetdisconnected"))
        check.click()
        expect(section.get_by_role("alert")).to_have_text(UNAVAILABLE)
        expect(check).to_be_enabled()
        expect(apply).to_be_hidden()
        page.unroute(VERSION_ROUTE)

        page.route(VERSION_ROUTE, lambda route: route.fulfill(status=200, json={"id": "invalid", "builtAt": "unknown"}))
        check.click()
        expect(section.get_by_role("alert")).to_have_text(UNAVAILABLE)
        expect(apply).to_be_hidden()
        page.unroute(VERSION_ROUTE)

        check.click()
        expect(section.get_by_role("status")).to_have_text(CURRENT)
        expect(section.get_by_role("alert")).to_be_hidden()
        expect(apply).to_be_hidden()
        expect(page.locator("html")).to_have_attribute("data-update-test", "original")

    def test_live_deployment_updates_web_and_android_without_losing_the_route_or_record(self):
        first = json.loads((self.first_build / "version.json").read_text(encoding="utf-8"))
        latest = json.loads((self.next_build / "version.json").read_text(encoding="utf-8"))
        app_version = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))["version"]
        for metadata in (first, latest):
            self.assertEqual(str(UUID(metadata["id"])), metadata["id"])
            self.assertEqual(metadata["version"], app_version)
            self.assertRegex(metadata["version"], r"^\d+\.\d+\.\d+$")
            self.assertIsNotNone(datetime.fromisoformat(metadata["builtAt"]).tzinfo)
        self.assertNotEqual(first["id"], latest["id"])
        old_assets = {asset.name for asset in (self.first_build / "assets").glob("*.js")}
        new_assets = {asset.name for asset in (self.next_build / "assets").glob("*.js")}
        replaced_assets = sorted(old_assets - new_assets)
        self.assertTrue(replaced_assets, "The next deployment must replace at least one JavaScript asset")

        for android in (False, True):
            with self.subTest(client="android" if android else "web"):
                page, server, origin = self.open(android=android)
                title = "更新前保存的事项"
                page.get_by_label("事项名称", exact=True).fill(title)
                page.get_by_role("button", name="添加事项", exact=True).click()
                saved = page.get_by_role("checkbox", name=f"为「{title}」标记完成")
                expect(saved).to_be_visible()
                page.evaluate("document.documentElement.dataset.updateTest = 'original'")

                # No Settings or More route has been visited in this document. Serve only the new deployment.
                server.static_dir = self.next_build
                self.assertEqual(page.request.get(f"{origin}/assets/{replaced_assets[0]}").status, 404)
                self.assertEqual(page.request.get(f"{origin}/version.json").json(), latest)
                section = self.open_settings(page, android=android)
                versions = section.locator(".app-update-versions dd")
                expect(versions.nth(0)).to_have_text(app_version)
                check = section.get_by_role("button", name="检查更新", exact=True)
                check.click()
                expect(section.get_by_role("status").get_by_text(AVAILABLE, exact=True)).to_be_visible()
                if android:
                    expect(section.get_by_role("status").get_by_text(
                        "Android App 已是最新版本。", exact=True,
                    )).to_be_visible()
                expect(versions.nth(1)).to_have_text(app_version)
                expect(page.locator("html")).to_have_attribute("data-update-test", "original")

                apply = section.get_by_role("button", name="更新并刷新", exact=True)
                summary_settings = page.get_by_role("region", name="首页摘要设置", exact=True)
                summary = summary_settings.get_by_role("checkbox", name="人生理想", exact=True)
                if not android:
                    expect(summary).to_be_enabled()
                    changed = not summary.is_checked()
                    summary.set_checked(changed)
                    expect(apply).to_be_disabled()
                    expect(section.get_by_text("请先保存首页摘要设置。", exact=True)).to_be_visible()
                    summary_settings.get_by_role("button", name="保存首页摘要设置", exact=True).click()
                    expect(apply).to_be_enabled()
                with page.expect_request(lambda request: request.resource_type == "document" and request.is_navigation_request()):
                    apply.click()
                expect(page.locator("html")).not_to_have_attribute("data-update-test", "original")
                expect(section).to_be_visible()
                self.assertEqual(urlsplit(page.url).fragment, "/settings")
                expect(section.locator(".app-update-versions dd").nth(0)).to_have_text(app_version)
                check.click()
                expect(section.get_by_role("status").get_by_text(CURRENT, exact=True)).to_be_visible()
                if android:
                    expect(section.get_by_role("status").get_by_text(
                        "Android App 已是最新版本。", exact=True,
                    )).to_be_visible()
                if not android:
                    expect(summary).to_be_checked(checked=changed)

                menu = page.get_by_role("navigation", name="底部导航" if android else "主导航")
                menu.get_by_role("link", name="首页" if android else "首页总览", exact=True).click()
                expect(saved).to_be_visible()

    def test_plain_offline_build_has_no_update_control(self):
        page, _, _ = self.open(static_dir=self.offline_build, cloud=False)
        section = self.open_settings(page)
        expect(section).to_be_hidden()
        expect(page.get_by_role("button", name="检查更新", exact=True)).to_be_hidden()

    def test_windows_installer_checks_on_demand_and_opens_the_private_download(self):
        windows = WindowsUpdate("1.9.0", "https://lifeos.example.test", "owner/private")
        windows._opener = Mock()
        windows._opener.open.side_effect = [
            OSError("offline"),
            BytesIO(b'{"version":null}'),
            BytesIO(b'{"version":"1.9.0"}'),
            BytesIO(b'{"version":"1.10.0"}'),
        ]
        page, _, _ = self.open(static_dir=self.offline_build, cloud=False, windows_update=windows)
        section = self.open_settings(page)
        check = section.get_by_role("button", name="检查更新", exact=True)
        download = section.get_by_role("button", name="下载 Windows 更新", exact=True)
        expect(section.locator(".app-update-versions dd").first).to_have_text("1.9.0")
        windows._opener.open.assert_not_called()

        check.click()
        expect(section.get_by_role("alert")).to_have_text(UNAVAILABLE)
        expect(download).to_be_hidden()
        check.click()
        expect(section.get_by_role("status")).to_have_text("还没有发布可下载的 Windows 版本。")
        check.click()
        expect(section.get_by_role("status")).to_have_text(CURRENT)
        check.click()
        expect(section.get_by_text("1.10.0", exact=True)).to_be_visible()
        expect(section.get_by_role("status")).to_have_text("发现 Windows 新版本。")
        expect(section.get_by_role("button", name="更新并刷新", exact=True)).to_be_hidden()

        summary = page.get_by_role("checkbox", name="人生理想", exact=True)
        summary.set_checked(not summary.is_checked())
        expect(download).to_be_disabled()
        page.get_by_role("button", name="保存首页摘要设置", exact=True).click()
        expect(download).to_be_enabled()
        page.evaluate("window.open = (url) => { document.documentElement.dataset.download = url }")
        download.click()
        expect(page.locator("html")).to_have_attribute(
            "data-download",
            "https://github.com/owner/private/releases/download/lifeos-windows-updates/LifeOS-Windows-x64-1.10.0-Setup.exe",
        )
        expect(section.get_by_role("status")).to_contain_text("请在浏览器下载列表中打开安装包")

    def test_android_update_check_shows_apk_version_and_download_action(self):
        page, _, _ = self.open(android=True)
        section = self.open_settings(page, android=True)
        check = section.get_by_role("button", name="检查更新", exact=True)

        page.route(
            "**/api/android/release*",
            lambda route: route.fulfill(
                status=200, json={"version": "1.0.3", "versionCode": 2, "size": 1024,
                                  "sha256": "a" * 64},
            ),
        )
        check.click()

        expect(section.get_by_text("发现 Android App 新版本。", exact=True)).to_be_visible()
        expect(section.get_by_text("1.0.3", exact=True)).to_be_visible()
        update = section.get_by_role("button", name="下载并安装 APK", exact=True)
        expect(update).to_be_visible()
        update.click()
        expect(section.get_by_role("alert")).to_have_text("无法获取或安装 Android 更新，请检查网络与安装权限后重试。")
