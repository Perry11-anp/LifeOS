import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, PHONE


class ActionDeletionBrowserTest(BrowserTest):
    def test_the_question_stands_beside_its_button_and_shows_failures(self):
        self.create("actions", title="待删除的临时事项")
        for options in ({"viewport": {"width": 1280, "height": 640}}, PHONE):
            with self.subTest(**options):
                page = self.page = self.open_page("/", **options)
                row = self.row("待删除的临时事项")
                question = self.dialog("删除「待删除的临时事项」？")
                original = row.bounding_box()
                phone = "is_mobile" in options
                trigger = self.button(f"{'' if phone else '删除'}「待删除的临时事项」{'的更多操作' if phone else ''}")
                self.menu(trigger, "删除") if phone else trigger.click()
                expect(question).to_contain_text("此操作无法撤销。")
                expect(self.button("取消", question)).to_be_focused()
                box, button, window = question.bounding_box(), trigger.bounding_box(), page.viewport_size
                self.assertLess(abs(box["y"] - button["y"] - button["height"]), 24)
                self.assertGreaterEqual(box["x"], 0)
                self.assertLessEqual(box["x"] + box["width"], window["width"])
                self.assertEqual(row.bounding_box(), original)
                page.keyboard.press("Escape")
                expect(question).to_have_count(0)
                expect(trigger).to_be_focused()
                expect(row).to_have_count(1)

        page = self.page
        self.menu(self.button("「待删除的临时事项」的更多操作"), "删除")
        endpoint = f"{self.origin}/api/actions/*"
        page.route(endpoint, lambda route: route.fulfill(status=500, json={"error": "暂时无法删除"}))
        self.button("删除", question).click()
        expect(question.get_by_role("alert")).to_have_text("暂时无法删除")
        page.unroute(endpoint)
        self.button("删除", question).click()
        expect(question).to_have_count(0)
        expect(row).to_have_count(0)

    def test_delete_linked_learning_action_from_its_source(self):
        page = self.page
        direction = self.create("learning-directions", name="配色")
        resource = self.create("learning-resources", name="色彩入门", directionId=direction, kind="book", status="active")
        action = self.create("actions", kind="learning", date=str(self.today), resourceId=resource, title="复习笔记")
        self.go(f"/learning?resource={resource}")
        self.menu(self.button("「复习笔记」的更多操作"), "删除")
        question = self.dialog("删除「复习笔记」？")
        expect(question).to_contain_text("该行动会同时从来源页和每日计划移除。")
        self.button("删除", question).click()
        expect(self.row("复习笔记")).to_have_count(0)
        page.reload()
        expect(self.region("色彩入门")).to_be_visible()
        expect(self.row("复习笔记")).to_have_count(0)
        self.navigate("首页总览")
        expect(page.get_by_text("今天还没有事项", exact=True)).to_be_visible()
        self.assertEqual(page.request.get(f"{self.origin}/api/actions/{action}").status, 404)

    def test_delete_practice_and_skill_updates_history_and_daily_plan(self):
        page = self.page
        piano = self.create("skills", name="钢琴")
        violin = self.create("skills", name="小提琴")
        day = str(self.today)
        first = self.create("actions", kind="practice", date=day, skillId=piano, title="慢练音阶",
                            result={"minutes": 10, "feedback": "手型更稳定", "practicedOn": day})
        scheduled = self.create("actions", kind="practice", date=day, skillId=piano, title="指法练习")
        retained = self.create("actions", kind="practice", date=day, skillId=violin, title="长弓练习")
        self.go(f"/practice?skill={piano}")
        skills = self.region("技能")
        self.button("删除「慢练音阶」").click()
        question = self.dialog("删除「慢练音阶」？")
        expect(question).to_contain_text("对应练习安排或练习结果也会移除。")
        self.button("删除", question).click()
        expect(self.row("慢练音阶")).to_have_count(0)
        expect(skills.get_by_role("listitem").filter(has_text="钢琴")).to_contain_text("0 次练习")

        self.button("删除「钢琴」").click()
        question = page.get_by_role("alertdialog", name="删除「钢琴」？")
        expect(question).to_contain_text("这个技能的全部练习安排和结果也会删除")
        self.button("删除", question).click()
        expect(self.region("小提琴")).to_be_visible()
        page.reload()
        expect(skills.get_by_role("link")).to_have_text(["小提琴"])
        self.navigate("首页总览")
        expect(self.row("长弓练习")).to_be_visible()
        expect(self.row("指法练习")).to_have_count(0)
        for action, found in ((first, False), (scheduled, False), (retained, True)):
            self.assertEqual(page.request.get(f"{self.origin}/api/actions/{action}").ok, found)


if __name__ == "__main__":
    unittest.main()
