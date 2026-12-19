from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving
from test_backup import seed_records


STATIC = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


def profile(path):
    return create_server("127.0.0.1", 0, data_dir=path, static_dir=STATIC, today=lambda: TODAY)


def navigate(page, label):
    page.get_by_role("navigation").get_by_role("link", name=label, exact=True).click()


def add_action(page, title):
    page.get_by_role("textbox", name="事项名称", exact=True).fill(title)
    page.get_by_role("button", name="添加事项", exact=True).click()
    expect(page.get_by_role("region", name="今日事项", exact=True).get_by_text(title, exact=True)).to_be_visible()


class BackupBrowserTest(unittest.TestCase):
    def test_export_preview_cancel_restore_and_reload_open_home(self):
        with TemporaryDirectory() as directory, isolated_browser() as browser:
            root = Path(directory)
            source = profile(root / "source")
            seed_records(source.database_path)
            file_path = root / "export.lifeos"
            with serving(source) as origin:
                page, _ = local_page(browser, origin)
                page.goto(origin)
                navigate(page, "数据与设置")
                with page.expect_download() as download:
                    page.get_by_role("button", name="导出完整备份").click()
                self.assertEqual(download.value.suggested_filename, "LifeOS-2026-11-22.lifeos")
                download.value.save_as(file_path)

            target = profile(root / "target")
            with serving(target) as origin:
                page, external_requests = local_page(browser, origin)
                page.goto(origin)
                add_action(page, "保留至确认")
                home = page.context.new_page()
                home.goto(origin)
                original_action = home.get_by_role("region", name="今日事项", exact=True).get_by_text("保留至确认", exact=True)
                expect(original_action).to_be_visible()
                navigate(page, "数据与设置")

                picker = page.get_by_label("选择本地备份")
                picker.set_input_files({"name": "bad.lifeos", "mimeType": "application/octet-stream", "buffer": b"invalid"})
                expect(page.get_by_role("alert")).to_contain_text("损坏")
                expect(original_action).to_be_visible()

                picker.set_input_files(file_path)
                confirmation = page.get_by_role("group", name="确认替换当前数据")
                expect(confirmation).to_contain_text("导出时间")
                confirmation.get_by_role("button", name="取消恢复").click()
                expect(confirmation).to_have_count(0)
                expect(page.get_by_text("已取消恢复。")).to_be_visible()
                expect(original_action).to_be_visible()

                picker.set_input_files(file_path)
                confirmation.get_by_role("button", name="确认替换").click()
                expect(page.get_by_text("备份已恢复。")).to_be_visible()
                expect(page.get_by_role("checkbox", name="人生理想", exact=True)).not_to_be_checked()
                expect(page.get_by_role("checkbox", name="刻意练习", exact=True)).to_be_checked()
                expect(home.get_by_role("checkbox", name="「慢练」已完成")).to_be_checked()
                expect(home.get_by_text("保留至确认", exact=True)).to_have_count(0)
                summaries = home.get_by_role("region", name="模块摘要")
                expect(summaries.get_by_role("heading", name="刻意练习", exact=True)).to_be_visible()
                expect(summaries.get_by_role("heading", name="人生理想", exact=True)).to_have_count(0)
                navigate(home, "人生理想")
                expect(home.get_by_role("heading", name="音乐理想", exact=True)).to_be_visible()
                navigate(home, "首页总览")
                add_action(home, "恢复后继续添加")
                self.assertEqual(external_requests, [])

    def test_saves_summary_preferences_and_applies_them_after_refresh(self):
        with TemporaryDirectory() as directory, isolated_browser() as browser:
            with serving(profile(Path(directory))) as origin:
                page, _ = local_page(browser, origin)
                page.goto(origin)
                expect(page.get_by_role("region", name="模块摘要").get_by_role("heading", name="人生理想")).to_be_visible()
                navigate(page, "数据与设置")
                page.get_by_role("checkbox", name="人生理想", exact=True).uncheck()
                page.get_by_role("button", name="保存首页摘要设置").click()
                expect(page.get_by_text("已保存首页摘要设置。")).to_be_visible()
                navigate(page, "首页总览")
                page.reload()
                summaries = page.get_by_role("region", name="模块摘要")
                expect(summaries.get_by_role("heading", name="刻意练习")).to_be_visible()
                expect(summaries.get_by_role("heading", name="人生理想")).to_have_count(0)
