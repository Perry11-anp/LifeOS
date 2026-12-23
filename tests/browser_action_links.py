import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, choose


class ActionLinkBrowserTest(BrowserTest):
    def test_home_and_source_can_choose_the_same_existing_action(self):
        page = self.page
        direction = self.create("learning-directions", name="色彩")
        resource = self.create("learning-resources", directionId=direction, name="配色笔记", kind="book", status="active")
        project = self.create("career-projects", name="项目甲")
        contact = self.create("career-contacts", name="同学甲")
        hobby = self.create("hobbies", name="摄影")
        cases = (
            (f"/career?project={project}", "下一步", "安排下一步", "项目甲", "事业发展 · 项目"),
            (f"/career?contact={contact}", "跟进事项", "安排跟进", "同学甲", "事业发展 · 人脉"),
            (f"/learning?resource={resource}", "行动安排", "添加行动", "色彩 · 配色笔记", "终身学习"),
            (f"/hobbies?hobby={hobby}", "行动安排", "添加行动", "摄影", "兴趣爱好"),
        )
        self.go("/")
        for index, (path, panel, add, option, source) in enumerate(cases):
            with self.subTest(source=source):
                title = f"保留同一事项 {index}"
                page.get_by_role("textbox", name="事项名称").fill(title)
                page.keyboard.press("Enter")
                row = self.row(title)
                expect(row).to_have_count(1)
                expect(row).to_contain_text("临时事项")

                self.go(path)
                self.menu(self.button(add, self.region(panel)), "关联已有事项")
                self.dialog("关联已有事项").get_by_role("button", name=title).click()
                linked = self.region(panel).get_by_role("listitem").filter(has_text=title)
                expect(linked).to_be_visible()
                self.navigate("首页总览")
                row.get_by_role("link", name=f"查看来源：{source}").click()
                expect(linked).to_be_visible()

                # Unlinking happens at once and leaves the action itself on its day.
                self.menu(self.button(f"「{title}」的更多操作"), "解除关联")
                expect(linked).to_have_count(0)
                self.navigate("首页总览")
                expect(row).to_contain_text("临时事项")
                self.button(f"编辑「{title}」").click()
                form = self.dialog("编辑事项")
                choose(form, "事项来源", option)
                self.submit(form, "保存事项")
                expect(row).to_contain_text(source)
                page.reload()
                row.get_by_role("link", name=f"查看来源：{source}").click()
                expect(linked).to_be_visible()
                self.navigate("首页总览")

    def test_name_date_and_source_change_in_one_form(self):
        goal = self.create("annual-goals", year=2026, title="办一场联展")
        self.create("month-goals", annualGoalId=goal, month="2026-11", title="选好作品")
        self.create("actions", title="挑照片")
        self.go("/")
        self.button("编辑「挑照片」").click()
        form = self.dialog("编辑事项")
        form.get_by_label("事项名称").fill("挑十张照片")
        choose(form, "事项来源", "2026年11月 · 选好作品")
        self.submit(form, "保存事项")
        expect(self.row("挑十张照片")).to_contain_text("年度计划")
        self.row("挑十张照片").get_by_role("link", name="查看来源：年度计划").click()
        expect(self.region("月目标").get_by_text("挑十张照片", exact=True)).to_be_visible()

    def test_home_can_reassign_completed_practice_without_losing_result(self):
        page = self.page
        original = self.create("skills", name="钢琴")
        self.create("skills", name="小提琴")
        goal = self.create("annual-goals", year=2026, title="演奏一首曲子")
        self.create("month-goals", annualGoalId=goal, month="2026-11", title="练第一段")
        practice = self.create("actions", kind="practice", title="慢练旋律", date=str(self.today), skillId=original)
        self.send("patch", f"actions/{practice}", result={
            "minutes": 15, "practicedOn": str(self.today), "feedback": "音准更稳定",
        })
        self.go("/")
        self.menu(self.button("「慢练旋律」的更多操作"), "编辑")
        form = self.dialog("编辑事项")
        choose(form, "关联技能", "小提琴")
        choose(form, "关联月目标", "2026年11月 · 练第一段")
        self.submit(form, "保存事项")
        row = self.row("慢练旋律")
        expect(row).to_contain_text("15 分钟")
        row.get_by_role("link", name="查看来源：刻意练习").click()
        expect(self.region("小提琴")).to_contain_text("音准更稳定")
        page.get_by_role("link", name="查看月目标").click()
        expect(self.region("月目标").get_by_role("link", name="练第一段")).to_have_attribute("aria-expanded", "true")


if __name__ == "__main__":
    unittest.main()
