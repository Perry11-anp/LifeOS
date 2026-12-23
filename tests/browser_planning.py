import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, choose, pick_date


class PlanningBrowserTest(BrowserTest):
    def progress(self, name):
        return self.page.get_by_role("progressbar", name=name, exact=True)

    def test_a02_a03_linked_practice_is_corrected_once_and_progress_is_independent(self):
        page = self.page
        self.go("/")
        self.navigate("人生理想")
        self.button("新建理想").click()
        form = self.dialog("新建理想")
        form.get_by_label("理想名称").fill("用音乐表达自己")
        self.submit(form, "保存理想")
        expect(self.region("用音乐表达自己")).to_be_visible()

        self.navigate("年度计划")
        self.button("新建年度目标").click()
        form = self.dialog("新建年度目标")
        form.get_by_label("年度目标名称").fill("弹熟 3 首曲子")
        form.get_by_role("radio", name="达到数量").check()
        form.get_by_label("目标值").fill("3")
        form.get_by_label("单位").fill("首")
        choose(form, "关联理想", "用音乐表达自己")
        self.submit(form, "保存年度目标")
        goal = self.region("弹熟 3 首曲子")
        expect(goal.get_by_text("0/3 首", exact=True)).to_be_visible()

        self.button("新建月目标").first.click()
        form = self.dialog("新建月目标")
        expect(form.get_by_role("combobox", name="计划月份")).to_have_text("11月")
        form.get_by_label("月目标名称").fill("弹熟第一首曲子")
        self.submit(form, "保存月目标")
        self.menu(self.button("添加行动"), "安排每日行动")
        form = self.dialog("安排每日行动")
        expect(form.get_by_role("button", name="执行日期")).to_have_accessible_name("执行日期 11月22日")
        form.get_by_label("事项名称").fill("整理乐谱")
        self.submit(form, "保存事项")
        expect(self.row("整理乐谱").last).to_be_visible()

        # The first practice needs a skill, then goes on where it was going.
        self.menu(self.button("添加行动"), "安排练习")
        form = self.dialog("新增技能")
        form.get_by_label("技能名称").fill("钢琴")
        self.button("保存技能", form).click()
        form = self.dialog("安排练习")
        expect(form.get_by_role("combobox", name="关联月目标")).to_have_text("11月 · 弹熟第一首曲子")
        form.get_by_label("练习名称").fill("分手慢练")
        form.get_by_label("练习难点").fill("左手换和弦")
        form.get_by_label("练习方法").fill("开节拍器慢练")
        self.submit(form, "保存练习")
        expect(self.region("已安排练习").get_by_text("分手慢练", exact=True)).to_be_visible()

        # On the day it is one row among the others, and completing it asks for the result.
        self.navigate("首页总览")
        page.get_by_role("textbox", name="事项名称").fill("取快递")
        page.keyboard.press("Enter")
        page.get_by_role("checkbox", name="为「取快递」标记完成").click()
        expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
        practice = self.row("分手慢练")
        expect(practice).to_have_count(1)
        page.get_by_role("checkbox", name="为「分手慢练」标记完成").click()
        form = self.dialog("完成练习")
        expect(form.get_by_label("练习时长（分钟）")).to_be_focused()
        form.get_by_label("练习时长（分钟）").fill("30")
        form.get_by_label("反馈").fill("左手节奏更稳了")
        form.get_by_label("下次改进点").fill("右手先分段")
        self.submit(form, "保存练习结果")
        expect(page.get_by_role("checkbox", name="「分手慢练」已完成")).to_be_checked()

        practice.get_by_role("link", name="查看来源：刻意练习").click()
        recorded = self.region("练习记录").get_by_role("listitem").filter(has_text="分手慢练")
        expect(recorded).to_have_count(1)
        expect(recorded).to_contain_text("左手节奏更稳了")
        self.button("更正练习结果「分手慢练」").click()
        form = self.dialog("更正练习结果")
        expect(form.get_by_text("分手慢练", exact=True)).to_be_visible()
        expect(form.get_by_label("练习时长（分钟）")).to_have_value("30")
        form.get_by_label("练习时长（分钟）").fill("25")
        self.submit(form, "保存练习结果")
        expect(recorded).to_have_count(1)
        skill = self.region("钢琴")
        expect(skill).to_contain_text("累计 25 分钟")
        expect(skill.get_by_text("左手节奏更稳了", exact=True)).to_be_visible()

        # Completed actions move the month, not the outcome of the year.
        recorded.get_by_role("link", name="查看月目标").click()
        self.expect_progress(self.progress("月目标行动完成进度"), 1, 2)
        self.expect_progress(goal.get_by_role("progressbar", name="年度成果进度"), 0, 3)
        self.button("编辑年度目标「弹熟 3 首曲子」").click()
        form = self.dialog("编辑年度目标")
        form.get_by_label("已达成值").fill("1")
        self.submit(form, "保存年度目标")
        self.expect_progress(goal.get_by_role("progressbar", name="年度成果进度"), 1, 3)
        goal.get_by_role("link", name="用音乐表达自己").click()
        self.region("关联年度目标").get_by_role("link", name="弹熟 3 首曲子").click()
        expect(goal.get_by_text("1/3 首", exact=True)).to_be_visible()

        self.navigate("首页总览")
        expect(practice).to_have_count(1)
        expect(practice).to_contain_text("25 分钟")
        ordinary = self.row("整理乐谱")
        self.button("改期「整理乐谱」").click()
        self.button("明天").click()
        expect(ordinary).to_have_count(0)
        pick_date(page, "查看日期", "2026-11-23")
        expect(ordinary).to_be_visible()
        expect(practice).to_have_count(0)
        self.button("返回今天").click()
        expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
        expect(practice).to_have_count(1)

    def test_two_direct_practices_add_results_without_creating_daily_actions(self):
        page = self.page
        self.create("skills", name="钢琴")
        self.go("/practice")
        progress = self.progress("练习完成进度")
        expect(page.get_by_text("还没有练习记录。", exact=True)).to_be_visible()
        expect(progress).to_have_count(0)

        for count in (1, 2):
            self.button("记录练习").click()
            form = self.dialog("记录练习")
            form.get_by_label("练习名称").fill("音阶")
            form.get_by_label("练习时长（分钟）").fill("10")
            self.submit(form, "保存练习")
            expect(self.region("钢琴")).to_contain_text(f"累计 {count * 10} 分钟")
            self.expect_progress(progress, count, count)

        page.reload()
        expect(self.region("练习记录").get_by_role("listitem").filter(has_text="音阶")).to_have_count(2)
        self.navigate("首页总览")
        expect(page.get_by_text("今天还没有事项", exact=True)).to_be_visible()
        self.navigate("刻意练习")
        self.button("安排练习").click()
        form = self.dialog("安排练习")
        form.get_by_label("练习名称").fill("热身")
        self.submit(form, "保存练习")
        self.expect_progress(progress, 2, 3)
        page.get_by_role("checkbox", name="为「热身」标记完成").click()
        form = self.dialog("完成练习")
        form.get_by_label("练习时长（分钟）").fill("5")
        self.submit(form, "保存练习结果")
        self.expect_progress(progress, 3, 3)

    def test_the_first_skill_leads_on_to_the_practice_that_asked_for_it(self):
        self.go("/practice?record=new")
        form = self.dialog("新增技能")
        form.get_by_label("技能名称").fill("书法")
        self.button("保存技能", form).click()
        form = self.dialog("记录练习")
        expect(form).to_be_visible()
        expect(self.page.get_by_role("dialog")).to_have_count(1)
        self.button("取消", form).click()
        expect(form).to_have_count(0)
        expect(self.region("书法")).to_be_visible()


if __name__ == "__main__":
    unittest.main()
