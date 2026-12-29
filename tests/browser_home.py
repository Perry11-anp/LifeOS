from contextlib import closing
import sqlite3
import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, pick_date


NAVIGATION = [
    "首页总览", "成功日记", "人生理想", "年度计划", "事业发展", "健康管理", "财富管理",
    "刻意练习", "终身学习", "兴趣爱好", "重要时刻", "数据与设置",
]


class HomeBrowserTest(BrowserTest):
    def test_navigation_order_and_reload(self):
        page = self.page
        self.go("/")
        expect(page.get_by_role("navigation").get_by_role("link")).to_have_text(NAVIGATION)
        for label in NAVIGATION[1:]:
            self.navigate(label)
            title = page.get_by_role("heading", name=label, exact=True, level=1)
            expect(title).to_be_visible()
            self.assertEqual(page.reload().status, 200)
            expect(title).to_be_visible()
            self.navigate("首页总览")
            expect(page.get_by_role("heading", name="今日计划")).to_be_visible()

    def test_days_are_one_step_apart_or_any_date_away(self):
        page = self.page
        tomorrow = self.create("actions", title="明天的事")
        self.send("patch", f"actions/{tomorrow}", date="2026-11-23")
        self.go("/")
        picker = page.get_by_role("button", name="查看日期")
        expect(picker).to_have_accessible_name("查看日期 11月22日")
        self.button("后一天").click()
        expect(page.get_by_role("heading", name="每日计划")).to_be_visible()
        expect(self.row("明天的事")).to_be_visible()

        # The keyboard walks the calendar from the day that is shown.
        picker.click()
        expect(page.locator("[data-reka-calendar-cell-trigger]:focus")).to_have_text("23")
        for key in ("ArrowDown", "ArrowLeft", "Enter"):
            page.keyboard.press(key)
        expect(picker).to_have_accessible_name("查看日期 11月29日")
        expect(picker).to_be_focused()

        # A far date is typed, with or without dashes.
        pick_date(page, "查看日期", "19980503")
        expect(picker).to_have_accessible_name("查看日期 1998年5月3日")
        self.button("返回今天").click()
        expect(page.get_by_role("heading", name="今日计划")).to_be_visible()

    def test_a01_shortcuts_save_in_source_modules_and_boards_show_the_latest(self):
        page = self.page
        self.go("/")
        boards = self.region("板块入口")
        expect(boards.get_by_role("heading", level=3)).to_have_count(10)
        page.get_by_role("link", name="记健康数据").click()
        form = self.dialog("记录健康数据")
        form.get_by_label("体重（公斤）").fill("71.25")
        self.submit(form, "保存健康记录")
        expect(self.region("健康记录").get_by_text("71.25 公斤")).to_be_visible()
        self.navigate("首页总览")
        health = boards.get_by_role("link", name="健康管理")
        expect(health).to_contain_text("当前体重71.25公斤")

        page.get_by_role("link", name="记一次练习").click()
        page.get_by_label("技能名称").fill("钢琴")
        self.button("保存技能").click()
        form = self.dialog("记录练习")
        form.get_by_label("练习名称").fill("慢练指法")
        form.get_by_label("练习时长（分钟）").fill("10")
        self.submit(form, "保存练习")
        expect(self.row("慢练指法")).to_be_visible()
        self.navigate("首页总览")
        practice = boards.get_by_role("link", name="刻意练习")
        expect(practice).to_contain_text("慢练指法")
        expect(practice).to_contain_text("10 分钟")

    def test_action_is_editable_after_reopening_browser_and_server(self):
        self.go("/")
        self.page.get_by_role("textbox", name="事项名称").fill("取快递")
        self.page.keyboard.press("Enter")
        self.page.get_by_role("checkbox", name="为「取快递」标记完成").click()
        done = self.page.get_by_role("checkbox", name="将「取快递」恢复为待完成")
        expect(done).to_be_checked()
        self.page.reload()
        expect(done).to_be_checked()

        self.origin = self.serve(self.directory / "profile")
        page = self.page = self.open_page("/")
        expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
        self.button("编辑「取快递」").click()
        form = self.dialog("编辑事项")
        form.get_by_label("事项名称").fill("下楼取快递")
        self.submit(form, "保存事项")
        page.get_by_role("checkbox", name="将「下楼取快递」恢复为待完成").click()
        expect(page.get_by_role("checkbox", name="为「下楼取快递」标记完成")).not_to_be_checked()

    def test_rescheduling_takes_one_tap_and_can_be_undone(self):
        page = self.page
        self.create("actions", title="整理乐谱")
        self.go("/")
        self.button("改期「整理乐谱」").click()
        self.button("明天").click()
        expect(self.row("整理乐谱")).to_have_count(0)
        expect(self.toast("已改到11月23日")).to_be_visible()
        self.button("撤销").click()
        expect(self.row("整理乐谱")).to_be_visible()
        page.reload()
        expect(self.row("整理乐谱")).to_be_visible()

    def test_new_actions_show_while_they_are_saved(self):
        page = self.page
        self.go("/")
        composer = page.get_by_role("form", name="新增事项")
        draft = composer.get_by_role("textbox", name="事项名称")
        add = self.button("添加事项", composer)
        # An empty box offers nothing to press.
        expect(add).to_have_count(0)
        draft.fill("   ")
        draft.press("Enter")
        expect(self.row("")).to_have_count(0)

        writes = []
        holding = True
        page.route(f"{self.origin}/api/actions", lambda route: (
            writes.append(route) if holding and route.request.method == "POST" else route.fallback()
        ))
        for title in ("整理会议笔记", "买菜"):
            draft.fill(title)
            with page.expect_request(lambda request: request.method == "POST"):
                draft.press("Enter")
            # The row shows before its save answers, and the box is free for the next one.
            expect(self.row(title)).to_be_visible()
            expect(draft).to_be_empty()
            expect(draft).to_be_editable()
        # It can be ticked right away; that is saved once the server knows it.
        bar = page.get_by_role("progressbar", name="事项完成进度")
        self.expect_progress(bar, 0, 2)
        ticked = page.get_by_role("checkbox", name="将「整理会议笔记」恢复为待完成")
        page.get_by_role("checkbox", name="为「整理会议笔记」标记完成").click()
        expect(ticked).to_be_checked()
        self.expect_progress(bar, 1, 2)

        # One that fails leaves the list and comes back into the empty box; the other one is kept.
        writes[1].fulfill(status=500, json={"error": "暂时无法保存"})
        expect(self.region("事项").get_by_role("alert")).to_have_text("「买菜」保存失败，请重试。")
        expect(draft).to_have_value("买菜")
        expect(self.row("买菜")).to_have_count(0)
        with page.expect_response(lambda response: response.request.method == "PATCH") as saved:
            writes[0].continue_()
        self.assertTrue(saved.value.ok)
        expect(ticked).to_be_checked()
        self.assertEqual(len(writes), 2)

        holding = False
        add.click()
        expect(page.get_by_role("checkbox", name="为「买菜」标记完成")).to_be_enabled()
        expect(self.region("事项").get_by_role("alert")).to_have_count(0)
        page.reload()
        expect(page.get_by_role("checkbox")).to_have_count(2)
        expect(ticked).to_be_checked()

    def test_ticked_actions_show_while_they_are_saved(self):
        page = self.page
        hobby = self.create("hobbies", name="绘画")
        self.create("actions", title="取快递")
        self.create("actions", kind="hobby", hobbyId=hobby, title="练习调色", date=self.today.isoformat())
        self.go("/")
        bar = page.get_by_role("progressbar", name="事项完成进度")
        updates = f"{self.origin}/api/actions/*"
        held = []
        page.route(updates, lambda route: held.append(route))

        # The box and the day's progress change before the save answers.
        with page.expect_request(updates):
            page.get_by_role("checkbox", name="为「取快递」标记完成").click()
        done = page.get_by_role("checkbox", name="将「取快递」恢复为待完成")
        expect(done).to_be_checked()
        self.expect_progress(bar, 1, 2)
        with page.expect_response(updates):
            held.pop().continue_()
        expect(done).to_be_checked()

        # A save that fails puts the box back and says why.
        page.unroute(updates)
        page.route(updates, lambda route: route.fulfill(status=500, json={"error": "暂时无法保存"}))
        done.click()
        expect(self.toast("保存失败，请重试。")).to_be_visible()
        expect(done).to_be_checked()
        self.expect_progress(bar, 1, 2)
        page.unroute(updates)

        # A page that reads everything again after a save shows the box at once too.
        self.navigate("兴趣爱好")
        page.get_by_role("link", name="绘画", exact=True).click()
        page.route(updates, lambda route: held.append(route))
        with page.expect_request(updates):
            page.get_by_role("checkbox", name="为「练习调色」标记完成").click()
        ticked = page.get_by_role("checkbox", name="将「练习调色」恢复为待完成")
        expect(ticked).to_be_checked()
        held.pop().continue_()
        self.expect_progress(page.get_by_role("progressbar", name="行动完成进度"), 1, 1)
        expect(ticked).to_be_checked()

    def test_database_failure_keeps_drafts_for_retry(self):
        page = self.page
        with closing(sqlite3.connect(self.database_path)) as connection, self.assertLogs("backend.server", level="ERROR") as log:
            def fail(operation):
                connection.execute(f"""
                    CREATE TRIGGER fail_action BEFORE {operation} ON actions
                    BEGIN SELECT RAISE(ABORT, 'test failure'); END;
                """)

            fail("INSERT")
            self.go("/")
            draft = page.get_by_role("textbox", name="事项名称")
            draft.fill("重试取快递")
            draft.press("Enter")
            expect(self.region("事项").get_by_role("alert")).to_contain_text("保存失败")
            expect(draft).to_have_value("重试取快递")
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM actions").fetchone()[0], 0)
            connection.execute("DROP TRIGGER fail_action")
            draft.press("Enter")
            checkbox = page.get_by_role("checkbox", name="为「重试取快递」标记完成")
            expect(checkbox).to_be_enabled()
            expect(draft).to_be_empty()

            fail("UPDATE")
            checkbox.click()
            expect(self.toast("保存失败")).to_be_visible()
            expect(checkbox).not_to_be_checked()
            self.assertEqual(connection.execute("SELECT completed FROM actions").fetchone()[0], 0)

            self.button("编辑「重试取快递」").click()
            form = self.dialog("编辑事项")
            name = form.get_by_label("事项名称")
            name.fill("下楼取快递")
            self.button("保存事项", form).click()
            expect(form.get_by_role("alert")).to_contain_text("保存失败")
            expect(name).to_have_value("下楼取快递")
            self.assertEqual(connection.execute("SELECT title FROM actions").fetchall(), [("重试取快递",)])
            connection.execute("DROP TRIGGER fail_action")
            self.submit(form, "保存事项")
            expect(page.get_by_role("checkbox", name="为「下楼取快递」标记完成")).to_be_visible()
        self.assertEqual(len(log.records), 3)


if __name__ == "__main__":
    unittest.main()
