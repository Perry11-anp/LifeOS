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

    def test_typing_a_date_keeps_focus_and_loads_that_day(self):
        with TemporaryDirectory() as directory, serving(self.server(Path(directory))) as origin, isolated_browser() as browser:
            page = self.visit_home(browser, origin)
            plan_date = page.get_by_label("查看日期")
            shown_day = page.locator(".home-header time")

            # Each arrow press commits a new date and starts a load; the field must stay usable throughout.
            # Which segment the arrows change depends on the browser's date format, so read the result back.
            plan_date.focus()
            for key in ("ArrowDown", "ArrowUp", "ArrowUp"):
                page.keyboard.press(key)
            expect(page.get_by_role("heading", name="每日计划")).to_be_visible()
            expect(plan_date).to_be_focused()
            chosen = plan_date.input_value()
            self.assertNotEqual(chosen, TODAY.isoformat())
            expect(shown_day).to_have_attribute("datetime", chosen)
            expect(plan_date).to_be_focused()

    def test_a01_shortcuts_save_in_source_modules_and_summary_setting_survives_reload(self):
        with TemporaryDirectory() as directory, serving(self.server(Path(directory))) as origin, isolated_browser() as browser:
            page = self.visit_home(browser, origin)
            nav = page.get_by_role("navigation")
            shortcuts = page.get_by_role("region", name="今日事项")
            summaries = page.get_by_role("region", name="模块摘要")
            expect(summaries.get_by_role("heading", level=3)).to_have_count(9)
            shortcuts.get_by_role("link", name="记健康数据").click()
            page.get_by_label("体重（公斤）").fill("71.25")
            page.get_by_role("button", name="保存健康记录").click()
            expect(page.get_by_text("71.25 公斤")).to_be_visible()
            nav.get_by_role("link", name="首页总览").click()
            health_card = summaries.locator('[data-module="health"]')
            expect(health_card).to_contain_text("当前体重")
            expect(health_card).to_contain_text("71.25公斤")

            shortcuts.get_by_role("link", name="记一次练习").click()
            page.get_by_label("技能名称").fill("钢琴")
            page.get_by_role("button", name="保存技能").click()
            editor = page.get_by_role("region", name="编辑练习")
            editor.get_by_label("练习名称").fill("慢练指法")
            editor.get_by_label("实际时长（分钟）").fill("10")
            editor.get_by_role("button", name="保存练习").click()
            expect(page.get_by_role("heading", name="慢练指法")).to_be_visible()

            nav.get_by_role("link", name="数据与设置").click()
            page.get_by_role("checkbox", name="健康管理", exact=True).uncheck()
            page.get_by_role("button", name="保存首页摘要设置").click()
            expect(page.get_by_text("已保存首页摘要设置。")).to_be_visible()
            nav.get_by_role("link", name="首页总览").click()
            page.reload()
            expect(summaries.get_by_role("heading", level=3)).to_have_count(8)
            expect(summaries.get_by_role("heading", name="健康管理")).to_have_count(0)
            practice_card = summaries.locator('[data-module="practice"]')
            expect(practice_card.get_by_text("慢练指法", exact=True)).to_be_visible()
            expect(practice_card.get_by_text("10 分钟", exact=True)).to_be_visible()
            nav.get_by_role("link", name="健康管理").click()
            expect(page.get_by_text("71.25 公斤")).to_be_visible()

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
