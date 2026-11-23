from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC = Path(__file__).resolve().parents[1] / "frontend" / "dist"


class MomentLinksBrowserTest(unittest.TestCase):
    def test_choose_change_and_unlink_moment_from_both_modules(self):
        with TemporaryDirectory() as directory:
            server = create_server(
                "127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC,
                today=lambda: date(2026, 11, 22),
            )
            with serving(server) as origin, isolated_browser() as browser:
                page, external = local_page(browser, origin)
                first, second = (
                    page.request.post(f"{origin}/api/annual-goals", data={
                        "title": title, "year": 2026, "completed": True,
                    }).json()["id"]
                    for title in ("写完短篇", "完成作品集")
                )
                page.goto(f"{origin}/#/moments")
                page.get_by_role("button", name="记录重要时刻").click()
                page.get_by_role("textbox", name="时刻名称").fill("第一次发表")
                page.get_by_role("combobox", name="关联年度目标").select_option(label="2026 年 · 写完短篇")
                page.get_by_role("button", name="保存时刻").click()
                page.get_by_role("link", name="查看年度目标 · 写完短篇").click()
                links = page.get_by_role("region", name="关联重要时刻")
                links.get_by_role("link", name="第一次发表 · 2026 年").click()
                expect(page.get_by_role("listitem").filter(has_text="第一次发表")).to_have_attribute("aria-current", "true")

                page.goto(f"{origin}/#/annual-plan?year=2026&goal={second}")
                links.get_by_role("combobox", name="已有重要时刻").select_option(
                    label="2026 年 · 第一次发表（当前目标：写完短篇）",
                )
                links.get_by_role("button", name="保存时刻关联").click()
                expect(links.get_by_role("link", name="第一次发表 · 2026 年")).to_be_visible()
                page.reload()
                links.get_by_role("link", name="第一次发表 · 2026 年").click()
                expect(page.get_by_role("link", name="查看年度目标 · 完成作品集")).to_be_visible()
                page.get_by_role("button", name="更正时刻").click()
                chooser = page.get_by_role("combobox", name="关联年度目标")
                expect(chooser).to_have_value(str(second))
                chooser.select_option(label="不关联年度目标")
                page.get_by_role("button", name="保存时刻").click()
                expect(page.get_by_role("link", name="查看年度目标 · 完成作品集")).to_have_count(0)

                page.goto(f"{origin}/#/annual-plan?year=2026&goal={first}")
                links.get_by_role("combobox", name="已有重要时刻").select_option(label="2026 年 · 第一次发表")
                links.get_by_role("button", name="保存时刻关联").click()
                links.get_by_role("button", name="解除关联：第一次发表").click()
                expect(links.get_by_role("combobox", name="已有重要时刻")).to_be_visible()
                page.reload()
                expect(links.get_by_role("combobox", name="已有重要时刻")).to_be_visible()
                expect(links.get_by_role("link", name="第一次发表 · 2026 年")).to_have_count(0)
                self.assertEqual(external, [])
