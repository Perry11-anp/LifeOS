import re
import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, PHONE, choose


class AnnualPlanBrowserTest(BrowserTest):
    page_options = {"viewport": {"width": 1440, "height": 900}}

    def progress(self, scope, name, value, maximum):
        self.expect_progress(scope.get_by_role("progressbar", name=name, exact=True), value, maximum)

    def month(self, name):
        return self.region("月目标").get_by_role("link", name=name, exact=True)

    def test_an_existing_goal_moves_between_dreams_and_can_be_unlinked(self):
        page = self.page
        memory = self.create("dreams", title="保留家庭记忆")
        archive = self.create("dreams", title="建立家庭档案")
        self.create("annual-goals", year=2025, title="整理相册", priority="本季优先", progress="已完成初选")
        goals = self.region("关联年度目标")
        linked = goals.get_by_role("link", name="整理相册")

        self.go(f"/dreams?dream={memory}")
        expect(goals).to_contain_text("还没有关联年度目标")
        self.menu(self.button("关联年度目标", goals), "关联已有目标")
        self.dialog("关联已有目标").get_by_role("button", name="整理相册").click()
        expect(linked).to_be_visible()
        page.reload()
        linked.click()
        detail = self.region("整理相册")
        expect(detail).to_contain_text("已完成初选")
        expect(detail).to_contain_text("本季优先")
        expect(page.get_by_role("combobox", name="计划年份")).to_have_text("2025 年")

        # Another dream may take it over; the picker says whose it is.
        self.go(f"/dreams?dream={archive}")
        self.menu(self.button("关联年度目标", goals), "关联已有目标")
        picker = self.dialog("关联已有目标")
        expect(picker).to_contain_text("当前关联：保留家庭记忆")
        picker.get_by_role("button", name="整理相册").click()
        linked.click()
        self.button("编辑年度目标「整理相册」").click()
        form = self.dialog("编辑年度目标")
        expect(form.get_by_role("combobox", name="关联理想")).to_have_text("建立家庭档案")
        choose(form, "关联理想", "保留家庭记忆")
        self.submit(form, "保存年度目标")
        detail.get_by_role("link", name="保留家庭记忆").click()

        self.button("解除关联「整理相册」").click()
        expect(linked).to_have_count(0)
        self.button("撤销", self.toast("已解除「整理相册」的关联")).click()
        expect(linked).to_be_visible()
        self.button("解除关联「整理相册」").click()
        expect(linked).to_have_count(0)
        page.reload()
        expect(goals).to_contain_text("还没有关联年度目标")

    def test_an_existing_practice_is_linked_from_a_month_and_unlinked_from_the_practice(self):
        goal = self.create("annual-goals", year=2026, title="演奏一首曲子")
        self.create("annual-goals", year=2026, title="练习音阶")
        month = self.create("month-goals", annualGoalId=goal, month="2026-11", title="练指法")
        skill = self.create("skills", name="钢琴")
        self.create("actions", kind="practice", title="节拍器慢练", date="2026-11-22", skillId=skill)
        self.create("actions", title="检查琴谱")
        path = f"/annual-plan?year=2026&month={month}"
        self.go(path)
        months = self.region("月目标")

        self.menu(self.button("添加行动"), "关联已有事项")
        self.dialog("关联已有事项").get_by_role("button", name="检查琴谱").click()
        expect(months.get_by_text("检查琴谱", exact=True)).to_be_visible()
        self.menu(self.button("「检查琴谱」的更多操作"), "解除关联")
        expect(months.get_by_text("检查琴谱", exact=True)).to_have_count(0)

        self.menu(self.button("添加行动"), "关联已有练习")
        self.dialog("关联已有练习").get_by_role("button", name="节拍器慢练").click()
        self.progress(months, "月目标行动完成进度", 0, 1)
        self.button("编辑月目标「练指法」").click()
        form = self.dialog("编辑月目标")
        choose(form, "所属年度目标", "练习音阶")
        self.submit(form, "保存月目标")
        expect(self.region("练习音阶")).to_be_visible()

        months.get_by_role("link", name="查看来源：刻意练习").click()
        self.button("编辑「节拍器慢练」").click()
        form = self.dialog("更正练习信息")
        expect(form.get_by_role("combobox", name="关联月目标")).to_have_text("11月 · 练指法")
        choose(form, "关联月目标", "无")
        self.submit(form, "保存练习")
        expect(self.page.get_by_role("link", name="查看月目标")).to_have_count(0)
        self.go(path)
        expect(months.get_by_text("还没有关联行动。")).to_be_visible()

    def test_year_goal_and_month_progress_follow_completion_and_actual_links(self):
        page = self.page
        annual = self.create("annual-goals", year=2026, title="创作五首曲子", unit="首", target=5, achieved=2)
        other = self.create("annual-goals", year=2026, title="熟悉乐器", completed=True)
        self.create("annual-goals", year=2025, title="旧目标", completed=True)
        november = self.create("month-goals", annualGoalId=annual, month="2026-11", title="录制曲子")
        december = self.create("month-goals", annualGoalId=annual, month="2026-12", title="合奏")
        self.create("month-goals", annualGoalId=annual, month="2026-10", title="整理谱架")
        other_month = self.create("month-goals", annualGoalId=other, month="2026-11", title="调音")
        done = self.create("actions", kind="plan", title="录制第一稿", monthGoalId=november, date="2026-11-22")
        self.send("patch", f"actions/{done}", completed=True)
        self.create("actions", kind="plan", title="录制第二稿", monthGoalId=november, date="2026-12-02")
        self.create("actions", kind="plan", title="调整琴弦", monthGoalId=other_month, date="2026-11-22")
        self.create("actions", title="无关每日事项")
        skill = self.create("skills", name="钢琴")
        result = {"minutes": 20, "practicedOn": "2026-12-01"}
        scheduled = self.create("actions", kind="practice", title="按计划练习", skillId=skill, monthGoalId=december, date="2026-12-01")
        self.send("patch", f"actions/{scheduled}", result=result)
        self.create("actions", kind="practice", title="临时练习", skillId=skill, monthGoalId=december, result=result)

        self.go(f"/annual-plan?year=2026&month={november}")
        goals, detail, months = self.region("年度目标"), self.region("创作五首曲子"), self.region("月目标")
        item = goals.get_by_role("listitem").filter(has_text="创作五首曲子")
        expect(item).to_have_attribute("aria-current", "true")
        expect(item).to_contain_text("2/5 首")
        expect(goals.get_by_role("listitem").filter(has_text="熟悉乐器")).to_contain_text("已完成")
        self.progress(goals, "年度目标完成进度", 1, 2)
        self.progress(detail, "年度成果进度", 2, 5)
        self.progress(detail, "关联行动进度", 2, 3)
        self.progress(months, "月目标行动完成进度", 1, 2)
        for name, meta in (("录制曲子", "11月1/2 项行动"), ("合奏", "12月1/1 项行动"), ("整理谱架", "10月")):
            row = months.get_by_role("listitem").filter(has=page.get_by_role("link", name=name, exact=True))
            expect(row.locator(".dotted").first).to_have_text(meta)

        page.get_by_role("checkbox", name="为「录制第二稿」标记完成").click()
        self.progress(months, "月目标行动完成进度", 2, 2)
        self.progress(detail, "关联行动进度", 3, 3)
        self.progress(detail, "年度成果进度", 2, 5)
        self.progress(goals, "年度目标完成进度", 1, 2)

        self.button("编辑年度目标「创作五首曲子」").click()
        form = self.dialog("编辑年度目标")
        form.get_by_label("已达成值").fill("5")
        self.submit(form, "保存年度目标")
        page.reload()
        self.progress(goals, "年度目标完成进度", 2, 2)
        self.progress(detail, "年度成果进度", 5, 5)
        self.progress(months, "月目标行动完成进度", 2, 2)
        goals.get_by_role("link", name="熟悉乐器").click()
        self.progress(self.region("熟悉乐器"), "关联行动进度", 0, 1)

    def test_a_dream_leads_to_a_goal_its_months_and_the_next_year(self):
        page = self.page
        dream = self.create("dreams", title="持续阅读和思考")
        self.go(f"/dreams?dream={dream}")
        self.button("为此理想新建年度目标").click()
        form = self.dialog("新建年度目标")
        expect(form.get_by_role("combobox", name="关联理想")).to_have_text("持续阅读和思考")
        form.get_by_label("年度目标名称").fill("写出第一篇读书报告")
        form.get_by_label("达成标准").fill("用自己的话讲清一条论点")
        self.submit(form, "保存年度目标")
        expect(page.get_by_role("dialog")).to_have_count(0)
        goal = self.region("写出第一篇读书报告")
        expect(goal).to_contain_text("用自己的话讲清一条论点")

        # A goal without a number is ticked in place.
        goal.get_by_role("checkbox", name="年度目标已完成").click()
        self.progress(self.region("年度目标"), "年度目标完成进度", 1, 1)

        self.button("新建月目标").first.click()
        form = self.dialog("新建月目标")
        form.get_by_label("月目标名称").fill("交付第一篇初稿")
        self.submit(form, "保存月目标")
        expect(self.month("交付第一篇初稿")).to_have_attribute("aria-expanded", "true")
        self.button("编辑月目标「交付第一篇初稿」").click()
        form = self.dialog("编辑月目标")
        form.get_by_label("月度回顾").fill("月底重新审读了论据")
        self.submit(form, "保存月目标")

        year = page.get_by_role("combobox", name="计划年份")
        self.button("下一年").click()
        expect(year).to_have_text("2027 年")
        expect(page.get_by_text("本年还没有年度目标", exact=True)).to_be_visible()
        self.button("新建年度目标").click()
        form = self.dialog("新建年度目标")
        form.get_by_label("年度目标名称").fill("写下一篇读书报告")
        choose(form, "关联理想", "持续阅读和思考")
        self.submit(form, "保存年度目标")
        expect(self.region("写下一篇读书报告")).to_be_visible()

        year.click()
        page.get_by_role("option", name="2026 年").click()
        expect(goal).to_be_visible()
        page.reload()
        expect(self.region("月目标")).to_contain_text("月底重新审读了论据")
        goal.get_by_role("link", name="持续阅读和思考").click()
        linked = self.region("关联年度目标").get_by_role("listitem")
        expect(linked.filter(has_text="写出第一篇读书报告")).to_contain_text("2026 年")
        expect(linked.filter(has_text="写下一篇读书报告")).to_contain_text("2027 年")

    def test_the_list_stands_beside_the_detail_and_before_it_on_a_phone(self):
        page = self.page
        for index in range(12):
            self.create("annual-goals", year=2026, title=f"目标 {index + 1}")
        self.go("/annual-plan?year=2026")
        goals = self.region("年度目标")
        first = self.region("目标 1")
        expect(first).to_be_visible()
        list_box, detail_box = goals.bounding_box(), first.bounding_box()
        self.assertLessEqual(list_box["x"] + list_box["width"], detail_box["x"])
        self.assertAlmostEqual(list_box["y"], detail_box["y"], delta=1)
        goals.get_by_role("link", name="目标 12", exact=True).click()
        expect(self.region("目标 12")).to_be_visible()
        page.mouse.wheel(0, 400)
        expect(goals).to_be_in_viewport()

        # On a phone the list comes alone; a goal takes its place, and the way back brings the list again.
        page = self.page = self.open_page("/annual-plan?year=2026", **PHONE)
        expect(goals_link := self.region("年度目标").get_by_role("link", name="目标 3", exact=True)).to_be_visible()
        expect(self.region("目标 1")).to_have_count(0)
        goals_link.tap()
        expect(self.region("目标 3")).to_be_in_viewport()
        expect(self.region("年度目标")).to_have_count(0)
        page.get_by_role("link", name="年度目标", exact=True).tap()
        expect(goals_link).to_be_visible()
        goals_link.tap()
        page.go_back()
        expect(goals_link).to_be_visible()


if __name__ == "__main__":
    unittest.main()
