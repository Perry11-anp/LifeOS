import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, PHONE


DESKTOP = {"viewport": {"width": 1440, "height": 900}}


class RowActionsBrowserTest(BrowserTest):
    page_options = DESKTOP

    def expect_opacity(self, locator, expected):
        locator.page.wait_for_function(
            """([element, expected]) => {
                let opacity = 1
                for (let node = element; node; node = node.parentElement) opacity *= Number(getComputedStyle(node).opacity)
                return opacity === expected
            }""",
            arg=[locator.element_handle(), expected],
        )

    def seed(self):
        """One row of every kind: (page, what the row shows, the name of its actions, the actions, what follows the name)."""
        day = str(self.today)
        self.create("actions", title="整理笔记")
        self.create("health-schedules", name="游泳", startsOn=day, intervalDays=7)
        dream = self.create("dreams", title="出版作品集")
        goal = self.create("annual-goals", title="完成作品集", year=2026, dreamId=dream)
        month = self.create("month-goals", annualGoalId=goal, month="2026-11", title="整理初稿")
        self.create("actions", title="检查论据", kind="plan", date=day, monthGoalId=month)
        skill = self.create("skills", name="指弹")
        self.create("actions", kind="practice", title="练习音阶", date=day, skillId=skill)
        done = self.create("actions", kind="practice", title="练习琶音", date=day, skillId=skill)
        self.send("patch", f"actions/{done}", result={"minutes": 15, "practicedOn": day})
        self.create("moments", title="第一次发表", year=2026)
        project = self.create("career-projects", name="报告")
        self.create("career-todos", projectId=project, title="整理图表")
        contact = self.create("career-contacts", name="顾敏")
        self.create("career-communications", contactId=contact, date=day, notes="分享资料")
        hobby = self.create("hobbies", name="绘画")
        self.create("hobby-entries", hobbyId=hobby, name="窗边", kind="work", date=day)
        self.create("health-records", kind="weight", date=day, value=7030)
        self.create("wealth-items", name="储蓄", kind="asset")
        return (
            ("/", "整理笔记", "整理笔记", ["改期", "编辑", "删除"]),
            ("/", "游泳", "游泳", ["改期", "删除本次运动"]),
            ("/", "练习琶音", "练习琶音", ["更正练习结果", "改期", "编辑", "删除"]),
            (f"/annual-plan?year=2026&goal={goal}&month={month}", "检查论据", "检查论据", ["改期", "编辑", "解除关联", "删除"]),
            (f"/practice?skill={skill}", "练习音阶", "练习音阶", ["改期", "编辑", "删除"]),
            (f"/dreams?dream={dream}", "完成作品集", "完成作品集", ["解除关联"]),
            ("/moments", "第一次发表", "第一次发表", ["编辑", "删除"]),
            (f"/career?project={project}", "整理图表", "整理图表", ["编辑", "删除"]),
            (f"/career?contact={contact}", "分享资料", "11月22日的沟通", ["更正沟通", "删除"]),
            (f"/hobbies?hobby={hobby}", "窗边", "窗边", ["编辑记录", "删除"]),
            ("/health", "70.3 公斤", "11月22日的体重", ["更正记录", "删除"]),
            ("/wealth", "储蓄", "储蓄", ["更正项目名称", "删除"]),
        )

    def actions_of(self, name):
        return self.page.get_by_role("main").get_by_role("group", name=f"「{name}」的操作", exact=True)

    def test_every_row_shows_its_actions_to_a_pointer_and_to_the_keyboard(self):
        page = self.page
        for path, text, name, labels in self.seed():
            with self.subTest(path=path, name=name):
                self.go(path)
                row = self.row(text).last
                actions = self.actions_of(name)
                expect(actions).to_be_attached()
                page.mouse.move(0, 0)
                self.expect_opacity(actions, 0)
                row.hover()
                self.expect_opacity(actions, 1)

                # Up to three icons stand in the row; of more, the first two and a menu with the rest.
                buttons = actions.get_by_role("button")
                inline, rest = (labels, []) if len(labels) <= 3 else (labels[:2], labels[2:])
                expect(buttons).to_have_count(len(inline) + bool(rest))
                boxes = [button.bounding_box() for button in buttons.all()]
                self.assertEqual({(box["width"], box["height"]) for box in boxes}, {(36, 36)})
                self.assertEqual({box["y"] for box in boxes}, {boxes[0]["y"]})
                for label, button in zip(inline, buttons.all()):
                    expect(button).to_have_accessible_name(f"{label}「{name}」")
                    expect(button).to_have_text("")
                if rest:
                    buttons.last.click()
                    expect(page.get_by_role("menuitem")).to_have_text(rest)
                    page.keyboard.press("Escape")
                    expect(page.get_by_role("menu")).to_have_count(0)

                page.mouse.move(0, 0)
                buttons.first.focus()
                self.expect_opacity(actions, 1)

    def test_every_row_has_one_button_with_a_menu_for_a_finger(self):
        cases = self.seed()
        self.page = self.open_page("/", **PHONE)
        page = self.page
        for path, text, name, labels in cases:
            with self.subTest(path=path, name=name):
                self.go(path)
                more = self.button(f"「{name}」的更多操作")
                expect(self.actions_of(name).get_by_role("button")).to_have_count(1)
                self.expect_reach(more)
                # An open menu hides the page behind it from assistive technology, so the row is not found by its role.
                row = page.locator("main li", has_text=text).last
                before = row.bounding_box()
                more.tap()
                expect(page.get_by_role("menuitem")).to_have_text(labels)
                for item in page.get_by_role("menuitem").all():
                    self.expect_reach(item)
                self.assertEqual(row.bounding_box(), before)
                page.keyboard.press("Escape")
                expect(page.get_by_role("menu")).to_have_count(0)

    def test_an_icon_is_named_by_a_tooltip_that_waits_and_stays_on_screen(self):
        page = self.page
        self.create("actions", title="整理笔记")
        self.go("/")
        tooltip = page.get_by_role("tooltip")
        self.row("整理笔记").hover()
        for label in ("改期", "编辑", "删除"):
            box = self.button(f"{label}「整理笔记」").bounding_box()
            page.mouse.move(box["x"] + 18, box["y"] + 18, steps=4)
            expect(tooltip).to_have_text(label)
        # Only the first one waits; the next ones follow the pointer.
        page.mouse.move(0, 0)
        expect(tooltip).to_have_count(0)
        page.get_by_role("banner").get_by_role("button", name="新建").hover()
        expect(tooltip).to_have_text("新建")
        bubble = page.locator("[data-reka-popper-content-wrapper]").bounding_box()
        self.assertGreaterEqual(bubble["x"], 0)
        self.assertLessEqual(bubble["x"] + bubble["width"], 1440)


if __name__ == "__main__":
    unittest.main()
