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
from uuid import UUID

from playwright.sync_api import expect

from backend.server import create_server
from backend.windows_updates import WindowsUpdate
from e2e_support import isolated_browser, local_page, serving


ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 11, 28)
CURRENT = "当前已是最新版本。"
UNAVAILABLE = "无法检查更新，请重试。"


class BrowserUpdateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_dir = Path(cls.enterClassContext(TemporaryDirectory(prefix="lifeos-update-builds-")))
        cls.cloud_build = build_dir / "cloud"
        cls.offline_build = build_dir / "offline"
        npm = which("npm.cmd" if os.name == "nt" else "npm")
        if npm is None:
            raise RuntimeError("npm is required to build the cloud browser test fixtures")
        for destination, cloud in ((cls.cloud_build, "1"), (cls.offline_build, "0")):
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
            "127.0.0.1", 0, data_dir=profile, static_dir=static_dir or self.cloud_build, today=lambda: TODAY,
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

    def test_web_pages_have_no_update_section(self):
        app_version = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))["version"]
        for build in (self.cloud_build, self.offline_build):
            with self.subTest(build=build.name):
                page, _, origin = self.open(static_dir=build, cloud=build == self.cloud_build)
                expect(self.open_settings(page)).to_be_hidden()
                expect(page.get_by_role("button", name="检查更新", exact=True)).to_be_hidden()
                expect(page.get_by_role("region", name="外观", exact=True)).to_be_visible()

                # version.json still tells which build is deployed.
                metadata = page.request.get(f"{origin}/version.json").json()
                self.assertEqual(str(UUID(metadata["id"])), metadata["id"])
                self.assertEqual(metadata["version"], app_version)
                self.assertIsNotNone(datetime.fromisoformat(metadata["builtAt"]).tzinfo)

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

    def test_android_app_checks_only_its_apk(self):
        page, _, _ = self.open(android=True)
        web_checks = []
        page.on("request", lambda request: web_checks.append(request.url) if "version.json" in request.url else None)
        section = self.open_settings(page, android=True)
        versions = section.locator(".app-update-versions dd")
        check = section.get_by_role("button", name="检查更新", exact=True)
        expect(versions).to_have_text(["1.0.2"])

        check.click()
        expect(section.get_by_role("status")).to_have_text("Android App 已是最新版本。")
        expect(versions).to_have_text(["1.0.2"])

        page.route(
            "**/api/android/release*",
            lambda route: route.fulfill(
                status=200, json={"version": "1.0.3", "versionCode": 2, "size": 1024,
                                  "sha256": "a" * 64},
            ),
        )
        check.click()
        expect(section.get_by_role("status")).to_have_text("发现 Android App 新版本。")
        expect(versions).to_have_text(["1.0.2", "1.0.3"])
        update = section.get_by_role("button", name="下载并安装 APK", exact=True)

        summary_settings = page.get_by_role("region", name="首页摘要设置", exact=True)
        summary = summary_settings.get_by_role("checkbox", name="人生理想", exact=True)
        summary.set_checked(not summary.is_checked())
        expect(update).to_be_disabled()
        expect(section.get_by_text("请先保存首页摘要设置。", exact=True)).to_be_visible()
        summary_settings.get_by_role("button", name="保存首页摘要设置", exact=True).click()
        expect(update).to_be_enabled()

        update.click()
        expect(section.get_by_role("alert")).to_have_text("无法获取或安装 Android 更新，请检查网络与安装权限后重试。")
        expect(section.get_by_role("button", name="更新并刷新", exact=True)).to_be_hidden()
        self.assertEqual(web_checks, [])
