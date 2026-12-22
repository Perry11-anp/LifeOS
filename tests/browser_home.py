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
            editor = page.get_by_role("dialog", name="记录练习")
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

    def test_new_actions_show_while_they_are_saved(self):
        with TemporaryDirectory() as directory, serving(self.server(Path(directory))) as origin, isolated_browser() as browser:
            page = self.visit_home(browser, origin)
            panel = page.get_by_role("region", name="今日事项")
            composer = panel.get_by_role("form", name="新增事项")
            draft = composer.get_by_role("textbox", name="事项名称")
            add = composer.get_by_role("button", name="添加事项", exact=True)
            expect(add).to_be_disabled()
            draft.fill("   ")
            expect(add).to_be_disabled()

            writes = []
            page.route(f"{origin}/api/actions", lambda route: (
                writes.append(route) if route.request.method == "POST" else route.fallback()
            ))
            for title in ("整理会议笔记", "买菜"):
                draft.fill(title)
                with page.expect_request(lambda request: request.method == "POST"):
                    draft.press("Enter")
                # The row shows before its save answers, and the box is free for the next one.
                row = panel.get_by_role("listitem").filter(has_text=title)
                expect(row).to_contain_text("正在添加…")
                expect(row.get_by_role("checkbox")).to_be_disabled()
                expect(row.get_by_role("button")).to_have_count(0)
                expect(draft).to_be_empty()
                expect(draft).to_be_editable()
            draft.press("Enter")
            expect(panel.get_by_role("progressbar")).to_have_attribute("aria-valuetext", "已完成 0 / 2 项")

            # One that fails leaves the list and comes back into the empty box; the other one is kept.
            writes[1].fulfill(status=500, json={"error": "暂时无法保存"})
            expect(composer.get_by_role("alert")).to_have_text("「买菜」保存失败，请重试。")
            expect(draft).to_have_value("买菜")
            expect(panel.get_by_role("listitem").filter(has_text="买菜")).to_have_count(0)
            writes[0].continue_()
            expect(panel.get_by_role("checkbox", name="为「整理会议笔记」标记完成")).to_be_enabled()
            expect(panel.get_by_text("正在添加…")).to_have_count(0)
            self.assertEqual(len(writes), 2)

            page.unroute(f"{origin}/api/actions")
            composer.get_by_role("button", name="添加事项", exact=True).click()
            expect(panel.get_by_role("checkbox", name="为「买菜」标记完成")).to_be_enabled()
            expect(composer.get_by_role("alert")).to_have_count(0)
            page.reload()
            expect(panel.get_by_role("checkbox")).to_have_count(2)

    def test_ticked_actions_show_while_they_are_saved(self):
        with TemporaryDirectory() as directory, serving(self.server(Path(directory))) as origin, isolated_browser() as browser:
            page, external_requests = local_page(browser, origin)
            self.addCleanup(self.assertEqual, external_requests, [])
            hobby = page.request.post(f"{origin}/api/hobbies", data={"name": "绘画"}).json()["id"]
            for values in ({"title": "取快递"}, {"kind": "hobby", "hobbyId": hobby, "title": "练习调色", "date": TODAY.isoformat()}):
                self.assertTrue(page.request.post(f"{origin}/api/actions", data=values).ok)
            page.goto(origin)
            panel = page.get_by_role("region", name="今日事项")
            progress = panel.get_by_role("progressbar")
            updates = f"{origin}/api/actions/*"
            held = []
            page.route(updates, lambda route: held.append(route))

            # The box and the day's progress change before the save answers.
            with page.expect_request(updates):
                panel.get_by_role("checkbox", name="为「取快递」标记完成").click()
            done = panel.get_by_role("checkbox", name="将「取快递」恢复为待完成")
            expect(done).to_be_checked()
            expect(panel.locator(".action-title.completed")).to_have_text("取快递")
            expect(progress).to_have_attribute("aria-valuetext", "已完成 1 / 2 项")
            with page.expect_response(updates):
                held.pop().continue_()
            expect(done).to_be_checked()

            # A save that fails puts the box back and the row says why.
            page.unroute(updates)
            page.route(updates, lambda route: route.fulfill(status=500, json={"error": "暂时无法保存"}))
            done.click()
            expect(panel.get_by_role("listitem").filter(has_text="取快递").get_by_role("alert")).to_have_text("保存失败，请重试。")
            expect(done).to_be_checked()
            expect(progress).to_have_attribute("aria-valuetext", "已完成 1 / 2 项")
            page.unroute(updates)

            # A page that reads everything again after a save shows the box at once too.
            page.get_by_role("navigation", name="主导航").get_by_role("link", name="兴趣爱好", exact=True).click()
            page.get_by_role("link", name="绘画", exact=True).click()
            page.route(updates, lambda route: held.append(route))
            with page.expect_request(updates):
                page.get_by_role("checkbox", name="为「练习调色」标记完成").click()
            expect(page.get_by_role("checkbox", name="将「练习调色」恢复为待完成")).to_be_checked()
            action_progress = page.get_by_role("progressbar", name="行动完成进度")
            expect(action_progress).to_have_attribute("value", "0")
            held.pop().continue_()
            expect(action_progress).to_have_attribute("value", "1")
            expect(page.get_by_role("checkbox", name="将「练习调色」恢复为待完成")).to_be_checked()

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
