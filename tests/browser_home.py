import sqlite3
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)
NAVIGATION = [
    "首页总览", "人生理想", "年度计划", "事业发展", "健康管理", "财富管理",
    "刻意练习", "终身学习", "兴趣爱好", "重要时刻", "数据与设置",
]


class HomeBrowserTest(unittest.TestCase):
    def server(self, data_dir):
        return create_server("127.0.0.1", 0, data_dir=data_dir, static_dir=STATIC_DIR, today=lambda: TODAY)

    def visit_home(self, browser, origin):
        page, external_requests = local_page(browser, origin)
        page.goto(origin)
        expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
        self.addCleanup(self.assertEqual, external_requests, [])
        return page

    def test_navigation_order_and_reload(self):
        with TemporaryDirectory() as directory, serving(self.server(Path(directory))) as origin:
            with isolated_browser() as browser:
                page = self.visit_home(browser, origin)
                nav = page.get_by_role("navigation")
                expect(nav.get_by_role("link")).to_have_text(NAVIGATION)
                for label in NAVIGATION[1:]:
                    nav.get_by_role("link", name=label, exact=True).click()
                    expect(page.get_by_role("heading", name=label, exact=True)).to_be_visible()
                    self.assertEqual(page.reload().status, 200)
                    expect(page.get_by_role("heading", name=label, exact=True)).to_be_visible()
                    nav.get_by_role("link", name="首页总览", exact=True).click()
                    expect(page.get_by_role("heading", name="今日计划")).to_be_visible()

    def test_action_is_editable_after_reopening_browser_and_server(self):
        with TemporaryDirectory() as directory:
            data_dir = Path(directory)
            with serving(self.server(data_dir)) as origin, isolated_browser() as browser:
                page = self.visit_home(browser, origin)
                expect(page.get_by_text("今天还没有事项。", exact=True)).to_be_visible()
                page.get_by_role("textbox", name="事项名称", exact=True).fill("取快递")
                page.get_by_role("button", name="添加事项", exact=True).click()
                page.get_by_role("checkbox", name="为「取快递」标记完成").click()
                expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
                page.reload()
                expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()

            with serving(self.server(data_dir)) as origin, isolated_browser() as browser:
                page = self.visit_home(browser, origin)
                expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
                page.get_by_role("button", name="更正", exact=True).click()
                page.get_by_role("textbox", name="修改事项名称").fill("下楼取快递")
                page.get_by_role("button", name="保存更正").click()
                expect(page.get_by_role("checkbox", name="将「下楼取快递」恢复为待完成")).to_be_checked()
                page.get_by_role("checkbox", name="将「下楼取快递」恢复为待完成").click()
                expect(page.get_by_role("checkbox", name="为「下楼取快递」标记完成")).not_to_be_checked()

    def test_database_failure_keeps_add_and_correction_drafts_for_retry(self):
        with TemporaryDirectory() as directory, serving(self.server(Path(directory))) as origin:
            with closing(sqlite3.connect(Path(directory) / "lifeos.sqlite3")) as connection:
                connection.execute("""
                    CREATE TRIGGER fail_action_insert BEFORE INSERT ON actions
                    BEGIN SELECT RAISE(ABORT, 'test failure'); END;
                """)
                with isolated_browser() as browser, self.assertLogs("backend.server", level="ERROR") as log:
                    page = self.visit_home(browser, origin)
                    draft = page.get_by_role("textbox", name="事项名称", exact=True)
                    add = page.get_by_role("button", name="添加事项", exact=True)
                    draft.fill("重试取快递")
                    add.click()
                    expect(page.get_by_role("alert")).to_contain_text("保存失败")
                    expect(draft).to_have_value("重试取快递")
                    self.assertEqual(connection.execute("SELECT COUNT(*) FROM actions").fetchone()[0], 0)

                    connection.execute("DROP TRIGGER fail_action_insert")
                    add.click()
                    expect(page.get_by_role("checkbox", name="为「重试取快递」标记完成")).to_be_visible()
                    expect(draft).to_be_empty()

                    connection.execute("""
                        CREATE TRIGGER fail_action_update BEFORE UPDATE ON actions
                        BEGIN SELECT RAISE(ABORT, 'test failure'); END;
                    """)
                    checkbox = page.get_by_role("checkbox", name="为「重试取快递」标记完成")
                    checkbox.click()
                    expect(page.get_by_role("alert")).to_contain_text("保存失败")
                    expect(checkbox).not_to_be_checked()
                    self.assertEqual(connection.execute("SELECT completed FROM actions").fetchone()[0], 0)

                    page.get_by_role("button", name="更正", exact=True).click()
                    correction = page.get_by_role("textbox", name="修改事项名称")
                    save = page.get_by_role("button", name="保存更正")
                    correction.fill("下楼取快递")
                    save.click()
                    expect(page.get_by_role("alert")).to_contain_text("保存失败")
                    expect(correction).to_have_value("下楼取快递")
                    self.assertEqual(connection.execute("SELECT title FROM actions").fetchall(), [("重试取快递",)])

                    connection.execute("DROP TRIGGER fail_action_update")
                    save.click()
                    expect(page.get_by_role("checkbox", name="为「下楼取快递」标记完成")).to_be_visible()
                    expect(correction).to_have_count(0)
                self.assertEqual(len(log.records), 3)
