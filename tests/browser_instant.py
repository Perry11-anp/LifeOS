"""What a person does shows at once, and is saved behind the page."""
from contextlib import contextmanager
import re
import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest


class InstantSaveBrowserTest(BrowserTest):
    def setUp(self):
        super().setUp()
        self.waiting = None
        self.answered = []
        self.page.route("**/api/**", self.hold)
        self.page.on("requestfinished", lambda request: request.method != "GET" and self.answered.append(request.url))

    def hold(self, route):
        if self.waiting is None or route.request.method == "GET":
            route.fallback()
        else:
            self.waiting.append(route)

    @contextmanager
    def held(self, saves):
        """No save gets an answer until the block ends; then they go through, `saves` in all, one after another where they have to."""
        self.waiting = waiting = []
        self.answered.clear()
        yield waiting
        self.waiting = None
        for route in waiting:
            route.continue_()
        for _ in range(250):
            if len(self.answered) >= saves:
                break
            self.page.wait_for_timeout(20)
        self.assertEqual(len(self.answered), saves, self.answered)

    def make(self, opener, title, save, item=None, **fields):
        """Fills in and sends a form. It closes before anything is saved."""
        if item:
            self.menu(opener, item)
        else:
            opener.click()
        form = self.dialog(title)
        for label, value in fields.items():
            form.get_by_label(label).fill(value)
        self.submit(form, save)

    def tick(self, title):
        self.page.get_by_role("checkbox", name=f"为「{title}」标记完成").click()
        done = self.page.get_by_role("checkbox", name=f"将「{title}」恢复为待完成")
        expect(done).to_be_checked()
        return done

    def expect_saved_address(self):
        """The address names what was made by the id the server gave it."""
        expect(self.page).not_to_have_url(re.compile("=-"))

    def test_a_plan_is_made_from_top_to_bottom_before_its_first_part_is_saved(self):
        self.go("/dreams")
        with self.held(saves=1):
            self.make(self.button("新建理想"), "新建理想", "保存理想", 理想名称="学会画画")
            expect(self.region("学会画画")).to_be_visible()

        self.go("/annual-plan")
        with self.held(saves=4) as waiting:
            self.make(self.button("新建年度目标"), "新建年度目标", "保存年度目标", 年度目标名称="完成第一张画")
            expect(self.region("完成第一张画")).to_be_visible()
            self.make(self.button("新建月目标").first, "新建月目标", "保存月目标", 月目标名称="画完草稿")
            self.make(self.button("添加行动"), "安排每日行动", "保存事项", item="安排每日行动", 事项名称="买画布")
            self.tick("买画布")
            # What belongs to something new is saved after it.
            self.assertEqual(len(waiting), 1)
        self.expect_saved_address()
        self.page.reload()
        done = self.page.get_by_role("checkbox", name="将「买画布」恢复为待完成")
        expect(done).to_be_checked()

        self.go("/practice")
        with self.held(saves=2):
            self.make(self.button("新增技能").first, "新增技能", "保存技能", 技能名称="素描")
            self.make(self.button("安排练习").first, "安排练习", "保存练习", 练习名称="画静物")
            expect(self.region("已安排练习").get_by_text("画静物", exact=True)).to_be_visible()
        self.expect_saved_address()
        self.page.reload()
        expect(self.region("已安排练习").get_by_text("画静物", exact=True)).to_be_visible()

    def test_projects_and_contacts_show_what_is_added_at_once(self):
        page = self.page
        self.go("/career")
        todo = page.get_by_role("textbox", name="To Do 名称")
        with self.held(saves=5) as waiting:
            self.make(self.button("新建项目").first, "新建项目", "保存项目", 项目名称="作品集")
            self.make(self.button("安排下一步"), "安排下一步", "保存事项", item="安排下一步", 事项名称="挑选作品")
            # One step is open at a time.
            expect(self.button("安排下一步")).to_have_count(0)
            self.tick("挑选作品")
            expect(self.button("安排下一步")).to_be_visible()
            todo.fill("写简介")
            todo.press("Enter")
            expect(todo).to_be_empty()
            self.tick("写简介")
            self.assertEqual(len(waiting), 1)
        self.expect_saved_address()
        page.reload()
        for title in ("挑选作品", "写简介"):
            expect(page.get_by_role("checkbox", name=f"将「{title}」恢复为待完成")).to_be_checked()

        followed_up = page.get_by_role("checkbox", name="将「联系顾敏」恢复为待完成")
        planned = page.get_by_role("checkbox", name="为「联系顾敏」标记完成")
        with self.held(saves=3):
            self.make(self.button("新建联系人").first, "新建联系人", "保存联系人", 联系人姓名="顾敏")
            self.menu(self.button("安排跟进"), "安排跟进")
            self.button("今天").click()
            expect(planned).to_be_visible()
            self.button("记录沟通").first.click()
            form = self.dialog("记录沟通")
            form.get_by_label("沟通要点").fill("寄出作品集")
            form.get_by_role("button", name="下次跟进日期").click()
            self.button("明天").click()
            self.submit(form, "保存沟通")
            # The conversation completes the follow-up and plans the next one.
            expect(self.region("沟通历史").get_by_text("寄出作品集", exact=True)).to_be_visible()
            expect(followed_up).to_be_checked()
            expect(planned).to_be_visible()
        page.reload()
        expect(followed_up).to_be_checked()
        planned.click()
        expect(followed_up).to_have_count(2)

    def test_libraries_and_records_show_what_is_added_at_once(self):
        page = self.page
        self.go("/learning")
        with self.held(saves=3):
            self.make(self.button("新建学习方向").first, "新建学习方向", "保存学习方向", 方向名称="色彩")
            self.make(self.button("新建资料").first, "新建资料", "保存资料", 资料名称="色彩辞典")
            page.get_by_role("link", name="色彩辞典", exact=True).click()
            self.make(self.button("添加行动"), "安排学习行动", "保存事项", item="安排学习行动", 事项名称="读第一章")
            expect(self.row("读第一章")).to_be_visible()
        self.expect_saved_address()

        self.go("/hobbies")
        with self.held(saves=2):
            self.make(self.button("新建爱好").first, "新建爱好", "保存爱好", 爱好名称="散步")
            self.make(self.button("添加活动或作品"), "添加活动或作品", "保存记录", item="记录活动", 活动或作品名称="沿河散步")
            expect(self.row("沿河散步")).to_be_visible()
        self.expect_saved_address()

        self.go("/moments")
        with self.held(saves=1):
            self.make(self.button("记录重要时刻").first, "记录重要时刻", "保存时刻", 时刻名称="第一次看画展")
            expect(self.row("第一次看画展")).to_be_visible()

        self.go("/journal")
        with self.held(saves=1):
            self.make(self.button("写成功日记").first, "写成功日记", "保存日记", 今日核心感受="踏实")
            expect(self.row("踏实")).to_be_visible()
        self.expect_saved_address()

        self.go("/health")
        with self.held(saves=2):
            self.make(self.button("记录健康数据").first, "记录健康数据", "保存健康记录", **{"体重（公斤）": "60"})
            expect(self.region("健康记录").get_by_text("60 公斤", exact=True)).to_be_visible()
            self.make(self.button("安排运动"), "安排运动", "保存运动安排", 运动项目="慢跑")
            page.get_by_role("checkbox", name="为「慢跑」标记完成").click()
            form = self.dialog("完成运动")
            form.get_by_label("运动时长（分钟）").fill("30")
            self.submit(form, "保存运动结果")
            expect(self.region("健康记录").get_by_role("listitem").filter(has_text="慢跑")).to_contain_text("30 分钟")

        self.go("/wealth")
        amount = page.get_by_role("textbox", name="存款")
        with self.held(saves=1):
            self.make(self.button("添加盘点项目").first, "添加盘点项目", "保存项目", 项目名称="存款")
            amount.fill("1200")
        expect(amount).to_have_value("1200")
        self.button("保存草稿").click()
        expect(self.toast("草稿")).to_be_visible()
        page.reload()
        expect(amount).to_have_value("1200")

    def test_a_form_opened_during_a_save_stays_open(self):
        # The month goal gets the id that its annual goal has too.
        goal = self.create("annual-goals", year=self.today.year, title="完成第一张画")
        self.go(f"/annual-plan?year={self.today.year}&goal={goal}")
        with self.held(saves=1):
            self.make(self.button("新建月目标").first, "新建月目标", "保存月目标", 月目标名称="画完草稿")
            self.button("编辑月目标「画完草稿」").click()
            form = self.dialog("编辑月目标")
            review = form.get_by_label("月度回顾")
            review.fill("比想象的慢")
        self.page.wait_for_url("**month=1")
        expect(review).to_have_value("比想象的慢")
        self.submit(form, "保存月目标")
        expect(self.region("月目标").get_by_text("比想象的慢", exact=True)).to_be_visible()

    def test_what_cannot_be_saved_comes_back_to_its_form(self):
        page = self.page
        self.go("/dreams")
        refused = {"status": 400, "json": {"error": "暂时无法保存"}}
        with self.held(saves=2) as waiting:
            self.make(self.button("新建理想"), "新建理想", "保存理想", 理想名称="学会画画")
            expect(self.region("学会画画")).to_be_visible()
            waiting.pop().fulfill(**refused)
            form = self.dialog("新建理想")
            expect(form.get_by_role("alert")).to_have_text("暂时无法保存")
            expect(form.get_by_label("理想名称")).to_have_value("学会画画")
            expect(self.region("学会画画")).to_have_count(0)
            self.assertTrue(page.url.endswith("#/dreams"), page.url)
            # It is not saved, so closing it asks first.
            self.button("取消", form).click()
            self.button("继续编辑").click()
            self.submit(form, "保存理想")
            expect(self.region("学会画画")).to_be_visible()
        self.expect_saved_address()

        # On another page by then, a toast says so.
        with self.held(saves=1) as waiting:
            self.make(self.button("新建理想"), "新建理想", "保存理想", 理想名称="去看极光")
            self.navigate("首页总览")
            waiting.pop().fulfill(**refused)
            expect(self.toast("暂时无法保存")).to_be_visible()

    def test_a_page_opened_again_during_a_save_still_shows_the_change(self):
        self.go("/")
        with self.held(saves=1):
            entry = self.page.get_by_role("textbox", name="事项名称", exact=True)
            entry.fill("取快递")
            entry.press("Enter")
            self.navigate("人生理想")
            expect(self.row("取快递")).to_have_count(0)
            self.navigate("首页总览")
            expect(self.row("取快递")).to_be_visible()
        expect(self.row("取快递")).to_have_count(1)
        self.tick("取快递")

    def test_the_last_of_quick_changes_is_the_one_that_is_saved(self):
        page = self.page
        self.create("actions", title="取快递")
        self.go("/")
        with self.held(saves=4) as waiting:
            for _ in range(2):
                self.tick("取快递").click()
                expect(page.get_by_role("checkbox", name="为「取快递」标记完成")).not_to_be_checked()
            self.assertEqual(len(waiting), 1)
        page.reload()
        expect(page.get_by_role("checkbox", name="为「取快递」标记完成")).not_to_be_checked()

    def test_the_browser_asks_before_closing_while_one_save_waits_for_another(self):
        page = self.page
        asked = []
        page.on("dialog", lambda dialog: (asked.append(dialog.type), dialog.dismiss()))
        self.go("/")
        entry = page.get_by_role("textbox", name="事项名称", exact=True)
        with self.held(saves=2):
            entry.fill("取快递")
            entry.press("Enter")
            # This one is on its way and goes on without the page.
            page.wait_for_timeout(100)
            self.assertFalse(self.asks_before_closing())
            self.tick("取快递")
            self.assertTrue(self.asks_before_closing())
            page.evaluate("() => void setTimeout(() => location.reload())")
            for _ in range(100):
                if asked:
                    break
                page.wait_for_timeout(20)
            self.assertEqual(asked, ["beforeunload"])
        page.reload()
        expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
        self.assertEqual(asked, ["beforeunload"])

    def asks_before_closing(self):
        return self.page.evaluate("() => !window.dispatchEvent(new Event('beforeunload', { cancelable: true }))")


if __name__ == "__main__":
    unittest.main()
