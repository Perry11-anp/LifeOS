from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


class RowActionsBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        self.browser = self.enterContext(isolated_browser())

    def open_page(self, **context_options):
        page, external = local_page(self.browser, self.origin, **context_options)
        self.addCleanup(self.assertEqual, external, [])
        for title in ("整理笔记", "归还图书"):
            response = page.request.post(f"{self.origin}/api/actions", data={"title": title})
            self.assertTrue(response.ok, response.text())
        response = page.request.post(f"{self.origin}/api/health-schedules", data={
            "name": "游泳", "startsOn": str(TODAY), "intervalDays": 7,
        })
        self.assertTrue(response.ok, response.text())
        page.goto(self.origin)
        return page

    def expect_opacity(self, locator, expected):
        locator.page.wait_for_function(
            """([element, expected]) => {
                let opacity = 1
                for (let node = element; node; node = node.parentElement) {
                    opacity *= Number(getComputedStyle(node).opacity)
                }
                return opacity === expected
            }""",
            arg=[locator.element_handle(), expected],
        )

    def test_desktop_rows_reveal_secondary_actions_on_hover_and_keyboard_focus(self):
        page = self.open_page(viewport={"width": 1440, "height": 900})
        first = page.locator(".action-row", has_text="整理笔记")
        second = page.locator(".action-row", has_text="归还图书")
        swim = page.locator(".action-row", has_text="游泳")
        reschedule = first.get_by_role("button", name="改期", exact=True)

        self.expect_opacity(reschedule, 0)
        self.expect_opacity(swim.get_by_role("button", name="改期", exact=True), 0)
        self.expect_opacity(first.get_by_role("checkbox"), 1)
        self.expect_opacity(swim.get_by_role("button", name="完成运动", exact=True), 1)
        expect(first.get_by_role("button", name="更多事项操作")).to_be_hidden()

        first.hover()
        self.expect_opacity(reschedule, 1)
        self.expect_opacity(second.get_by_role("button", name="改期", exact=True), 0)

        page.mouse.move(0, 0)
        self.expect_opacity(reschedule, 0)
        second.get_by_role("checkbox").focus()
        page.keyboard.press("Tab")
        second_reschedule = second.get_by_role("button", name="改期", exact=True)
        expect(second_reschedule).to_be_focused()
        self.expect_opacity(second_reschedule, 1)
        self.expect_opacity(reschedule, 0)

    def test_narrow_desktop_rows_keep_secondary_actions_visible(self):
        page = self.open_page(viewport={"width": 390, "height": 844})
        first = page.locator(".action-row", has_text="整理笔记")
        self.expect_opacity(first.get_by_role("button", name="改期", exact=True), 1)

    def test_touch_rows_open_secondary_actions_with_the_more_button(self):
        page = self.open_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        first = page.locator(".action-row", has_text="整理笔记")
        swim = page.locator(".action-row", has_text="游泳")
        more = first.get_by_role("button", name="更多事项操作")
        reschedule = first.get_by_role("button", name="改期", exact=True)

        expect(reschedule).to_be_hidden()
        expect(swim.get_by_role("button", name="改期", exact=True)).to_be_hidden()
        expect(swim.get_by_role("button", name="完成运动", exact=True)).to_be_visible()
        for button in (more, swim.get_by_role("button", name="更多运动操作")):
            bounds = button.bounding_box()
            self.assertGreaterEqual(bounds["width"], 44)
            self.assertGreaterEqual(bounds["height"], 44)

        offset = more.bounding_box()["y"] - first.bounding_box()["y"]
        more.tap()
        collapse = first.get_by_role("button", name="收起事项操作")
        expect(collapse).to_have_attribute("aria-expanded", "true")
        expect(reschedule).to_be_visible()
        row_top = first.bounding_box()["y"]
        self.assertEqual(collapse.bounding_box()["y"] - row_top, offset)
        self.assertGreater(reschedule.bounding_box()["y"] - row_top, offset)
        expect(page.locator(".action-row", has_text="归还图书").get_by_role("button", name="改期")).to_be_hidden()

        reschedule.tap()
        expect(page.get_by_label("新的执行日期")).to_be_visible()

        swim.get_by_role("button", name="更多运动操作").tap()
        expect(swim.get_by_role("button", name="改期", exact=True)).to_be_visible()
        expect(swim.get_by_role("button", name="删除本次运动")).to_be_visible()
        swim.get_by_role("button", name="收起运动操作").tap()
        expect(swim.get_by_role("button", name="改期", exact=True)).to_be_hidden()

    def post(self, page, resource, **fields):
        response = page.request.post(f"{self.origin}/api/{resource}", data=fields)
        self.assertTrue(response.ok, response.text())
        return response.json()

    def test_row_actions_are_icon_buttons_named_by_tooltips_above_them(self):
        page = self.open_page(viewport={"width": 1440, "height": 900})
        run = self.post(page, "health-schedules", name="晨跑", startsOn=str(TODAY), intervalDays=1)
        done = page.request.patch(f"{self.origin}/api/health-occurrence", data={
            "scheduleId": run["id"], "originalDate": str(TODAY), "performedOn": str(TODAY), "minutes": 30,
        })
        self.assertTrue(done.ok, done.text())
        page.reload()
        first = page.locator(".action-row", has_text="整理笔记")
        run_row = page.locator(".action-row", has_text="晨跑")

        first.hover()
        names = ("改期", "更正", "设置关联", "删除事项")
        controls = [first.get_by_role("button", name=name, exact=True) for name in names]
        boxes = [control.bounding_box() for control in controls]
        for control, name, box in zip(controls, names, boxes):
            expect(control).to_have_attribute("data-tooltip", name)
            expect(control).to_have_text("")
            self.assertEqual((box["width"], box["height"]), (32, 32))
        for previous, following in zip(boxes, boxes[1:]):
            self.assertEqual(following["x"] - previous["x"] - previous["width"], 8)

        # One shared tooltip sits 8px above the hovered button, stays while the pointer moves onto it and
        # closes with Esc; keyboard focus shows it at once (WCAG 1.4.13).
        controls[0].hover()
        tooltip = page.locator(".tooltip")
        expect(tooltip).to_have_text("改期")
        expect(tooltip).to_be_visible()
        tip = tooltip.bounding_box()
        self.assertAlmostEqual(tip["y"] + tip["height"], boxes[0]["y"] - 8, delta=1)
        self.assertAlmostEqual(tip["x"] + tip["width"] / 2, boxes[0]["x"] + boxes[0]["width"] / 2, delta=1)
        page.mouse.move(tip["x"] + tip["width"] / 2, tip["y"] + tip["height"] / 2, steps=4)
        page.wait_for_timeout(300)
        expect(tooltip).to_be_visible()
        page.keyboard.press("Escape")
        expect(tooltip).to_be_hidden()
        controls[1].focus()
        expect(tooltip).to_have_text("更正")
        expect(tooltip).to_be_visible()
        page.keyboard.press("Escape")
        expect(tooltip).to_be_hidden()
        expect(controls[1]).to_be_focused()
        controls[1].hover()
        expect(tooltip).to_have_text("更正")
        expect(tooltip).to_be_visible()

        # A finished activity corrects its result from the row actions instead of a second main button.
        expect(run_row.get_by_role("button", name="完成运动")).to_have_count(0)
        correct = run_row.get_by_role("button", name="更正运动结果", exact=True)
        self.expect_opacity(correct, 0)
        run_row.hover()
        self.expect_opacity(correct, 1)
        expect(correct).to_have_attribute("data-tooltip", "更正运动结果")
        expect(correct).to_have_text("")
        run_delete = run_row.get_by_role("button", name="删除运动结果").bounding_box()
        self.assertEqual(run_delete["x"] + run_delete["width"], boxes[-1]["x"] + boxes[-1]["width"])

    def test_touch_row_opens_a_full_set_of_actions_on_one_line_under_the_more_button(self):
        page = self.open_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        skill = self.post(page, "skills", name="指弹")
        practice = self.post(page, "actions", kind="practice", title="练习音阶", date=str(TODAY), skillId=skill["id"])
        saved = page.request.patch(f"{self.origin}/api/actions/{practice['id']}", data={
            "result": {"minutes": 15, "practicedOn": str(TODAY)},
        })
        self.assertTrue(saved.ok, saved.text())
        page.reload()
        row = page.locator(".action-row", has_text="练习音阶")
        row.get_by_role("button", name="更多事项操作").tap()
        group = row.get_by_role("group", name="事项操作")
        controls = [group.get_by_role("link", name="查看来源"), *(
            group.get_by_role("button", name=name, exact=True)
            for name in ("更正练习结果", "改期", "更正", "设置关联", "删除事项")
        )]
        boxes = [control.bounding_box() for control in controls]
        self.assertEqual({box["y"] for box in boxes}, {boxes[0]["y"]})
        self.assertTrue(all(min(box["width"], box["height"]) >= 44 for box in boxes))
        collapse = row.get_by_role("button", name="收起事项操作").bounding_box()
        self.assertEqual(boxes[-1]["x"] + boxes[-1]["width"], collapse["x"] + collapse["width"])

    def test_list_rows_on_other_pages_use_icon_buttons_revealed_on_hover(self):
        page = self.open_page(viewport={"width": 1440, "height": 900})
        dream = self.post(page, "dreams", title="出版作品集")
        goal = self.post(page, "annual-goals", title="完成作品集", year=TODAY.year, dreamId=dream["id"])
        month = self.post(page, "month-goals", annualGoalId=goal["id"], month="2026-11", title="整理初稿")
        self.post(page, "actions", title="检查论据", kind="plan", date=str(TODAY), monthGoalId=month["id"])
        skill = self.post(page, "skills", name="指弹")
        self.post(page, "actions", kind="practice", title="练习音阶", date=str(TODAY), skillId=skill["id"])
        done = self.post(page, "actions", kind="practice", title="练习琶音", date=str(TODAY), skillId=skill["id"])
        saved = page.request.patch(f"{self.origin}/api/actions/{done['id']}", data={
            "result": {"minutes": 15, "practicedOn": str(TODAY)},
        })
        self.assertTrue(saved.ok, saved.text())
        self.post(page, "moments", title="第一次发表", year=TODAY.year)
        project = self.post(page, "career-projects", name="报告")
        self.post(page, "career-todos", projectId=project["id"], title="整理图表")
        contact = self.post(page, "career-contacts", name="顾敏")
        self.post(page, "career-communications", contactId=contact["id"], date=str(TODAY), notes="分享资料")
        hobby = self.post(page, "hobbies", name="绘画")
        self.post(page, "hobby-entries", hobbyId=hobby["id"], name="窗边", kind="work", date=str(TODAY))

        cases = (
            ("moments", "第一次发表", "更正时刻", "更正时刻"),
            (f"career?project={project['id']}", "整理图表", "编辑 To Do：整理图表", "编辑 To Do"),
            (f"career?contact={contact['id']}", "分享资料", "更正沟通", "更正沟通"),
            (f"annual-plan?year={TODAY.year}&goal={goal['id']}&month={month['id']}", "检查论据", "更正行动", "更正行动"),
            (f"annual-plan?year={TODAY.year}&goal={goal['id']}&month={month['id']}", "检查论据", "解除事项关联", "解除事项关联"),
            (f"practice?skill={skill['id']}", "练习音阶", "更正练习信息", "更正练习信息"),
            (f"practice?skill={skill['id']}", "练习琶音", "更正练习结果", "更正练习结果"),
            (f"hobbies?hobby={hobby['id']}", "窗边", "编辑记录", "编辑记录"),
        )
        for path, text, name, tooltip in cases:
            with self.subTest(path=path, name=name):
                page.goto(f"{self.origin}/#/{path}")
                row = page.locator(".hover-row", has_text=text)
                button = row.get_by_role("button", name=name, exact=True)
                expect(button).to_be_attached()
                page.mouse.move(0, 0)
                self.expect_opacity(button, 0)
                row.hover()
                self.expect_opacity(button, 1)
                expect(button).to_have_attribute("data-tooltip", tooltip)
                expect(button).to_have_text("")
                box = button.bounding_box()
                self.assertEqual((box["width"], box["height"]), (32, 32))

        # A practice keeps one main button until it is done; afterwards its result is corrected from the icons.
        page.goto(f"{self.origin}/#/practice?skill={skill['id']}")
        page.mouse.move(0, 0)
        self.expect_opacity(page.locator(".hover-row", has_text="练习音阶").get_by_role("button", name="完成练习"), 1)
        expect(page.locator(".hover-row", has_text="练习琶音").get_by_role("button", name="完成练习")).to_have_count(0)

        # Rows that only link elsewhere keep their single unlink icon in view.
        page.goto(f"{self.origin}/#/dreams?dream={dream['id']}")
        unlink = page.get_by_role("button", name="解除关联：完成作品集")
        self.expect_opacity(unlink, 1)
        expect(unlink).to_have_attribute("data-tooltip", "解除关联")
        expect(unlink).to_have_text("")
        box = unlink.bounding_box()
        self.assertEqual((box["width"], box["height"]), (32, 32))

    def test_touch_list_rows_on_other_pages_open_icons_under_the_more_button(self):
        page = self.open_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        skill = self.post(page, "skills", name="指弹")
        self.post(page, "actions", kind="practice", title="练习音阶", date=str(TODAY), skillId=skill["id"])
        page.goto(f"{self.origin}/#/practice?skill={skill['id']}")
        row = page.locator(".hover-row", has_text="练习音阶")
        finish = row.get_by_role("button", name="完成练习")
        edit = row.get_by_role("button", name="更正练习信息")
        expect(finish).to_be_visible()
        expect(edit).to_be_hidden()

        row.get_by_role("button", name="更多练习操作").tap()
        collapse = row.get_by_role("button", name="收起练习操作")
        expect(collapse).to_have_attribute("aria-expanded", "true")
        expect(edit).to_be_visible()
        more_box, finish_box = collapse.bounding_box(), finish.bounding_box()
        self.assertAlmostEqual(finish_box["y"] + finish_box["height"] / 2, more_box["y"] + more_box["height"] / 2, delta=1)
        boxes = [edit.bounding_box(), row.get_by_role("button", name="删除练习").bounding_box()]
        self.assertEqual({box["y"] for box in boxes}, {boxes[0]["y"]})
        self.assertGreaterEqual(boxes[0]["y"], more_box["y"] + more_box["height"])
        self.assertTrue(all(min(box["width"], box["height"]) >= 44 for box in boxes))
        self.assertAlmostEqual(boxes[-1]["x"] + boxes[-1]["width"], more_box["x"] + more_box["width"], delta=0.5)

    def seed_records(self, page):
        for day, value in (("2026-11-21", 7100), ("2026-11-22", 7030)):
            response = page.request.post(f"{self.origin}/api/health-records", data={
                "kind": "weight", "date": day, "value": value,
            })
            self.assertTrue(response.ok, response.text())
        for name, kind in (("储蓄", "asset"), ("信用卡", "liability")):
            response = page.request.post(f"{self.origin}/api/wealth-items", data={"name": name, "kind": kind})
            self.assertTrue(response.ok, response.text())

    def test_desktop_health_and_wealth_rows_reveal_actions_on_hover_and_focus(self):
        page = self.open_page(viewport={"width": 1440, "height": 900})
        self.seed_records(page)
        page.goto(f"{self.origin}/#/health")
        history = page.get_by_role("list", name="健康记录历史").locator("li")
        latest, earlier = history.nth(0), history.nth(1)
        correct = latest.get_by_role("button", name="更正记录")
        self.expect_opacity(correct, 0)
        self.expect_opacity(latest.get_by_role("button", name="删除健康记录"), 0)
        latest.hover()
        self.expect_opacity(correct, 1)
        self.expect_opacity(earlier.get_by_role("button", name="更正记录"), 0)
        correct.click()
        expect(page.get_by_role("form", name="健康数据")).to_be_visible()

        page.get_by_text("全部运动安排", exact=True).click()
        schedule = page.get_by_role("group", name="运动安排操作")
        page.mouse.move(0, 0)
        self.expect_opacity(schedule.get_by_role("button", name="设置结束日期"), 0)
        schedule.get_by_role("button", name="设置结束日期").hover()
        self.expect_opacity(schedule.get_by_role("button", name="设置结束日期"), 1)

        page.goto(f"{self.origin}/#/wealth")
        rename = page.get_by_role("button", name="更正储蓄名称")
        page.mouse.move(0, 0)
        self.expect_opacity(rename, 0)
        expect(page.get_by_label("储蓄（元）")).to_be_visible()
        page.get_by_label("储蓄（元）").focus()
        self.expect_opacity(rename, 1)
        self.expect_opacity(page.get_by_role("button", name="更正信用卡名称"), 0)
        expect(page.get_by_role("button", name="更多储蓄项目操作")).to_be_hidden()

    def test_touch_health_and_wealth_rows_open_actions_with_the_more_button(self):
        page = self.open_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        self.seed_records(page)
        page.goto(f"{self.origin}/#/health")
        latest = page.get_by_role("list", name="健康记录历史").locator("li").nth(0)
        more = latest.get_by_role("button", name="更多健康记录操作")
        expect(latest.get_by_role("button", name="更正记录")).to_be_hidden()
        more_box = more.bounding_box()
        self.assertGreaterEqual(more_box["width"], 44)
        self.assertGreaterEqual(more_box["height"], 44)
        offset = more_box["y"] - latest.bounding_box()["y"]
        more.tap()
        collapse = latest.get_by_role("button", name="收起健康记录操作")
        expect(collapse).to_have_attribute("aria-expanded", "true")
        self.assertEqual(collapse.bounding_box()["y"] - latest.bounding_box()["y"], offset)
        expect(latest.get_by_role("button", name="更正记录")).to_be_visible()
        expect(page.get_by_role("list", name="健康记录历史").locator("li").nth(1)
               .get_by_role("button", name="更正记录")).to_be_hidden()

        page.goto(f"{self.origin}/#/wealth")
        rename = page.get_by_role("button", name="更正储蓄名称")
        expect(page.get_by_label("储蓄（元）")).to_be_visible()
        expect(rename).to_be_hidden()
        page.get_by_role("button", name="更多储蓄项目操作").tap()
        expect(rename).to_be_visible()
        expect(page.get_by_role("button", name="更正信用卡名称")).to_be_hidden()
        page.get_by_role("button", name="收起储蓄项目操作").tap()
        expect(rename).to_be_hidden()


if __name__ == "__main__":
    unittest.main()
