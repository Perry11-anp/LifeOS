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

        more_top = more.bounding_box()["y"]
        more.tap()
        collapse = first.get_by_role("button", name="收起事项操作")
        expect(collapse).to_have_attribute("aria-expanded", "true")
        expect(reschedule).to_be_visible()
        self.assertEqual(collapse.bounding_box()["y"], more_top)
        self.assertGreater(reschedule.bounding_box()["y"], more_top)
        expect(page.locator(".action-row", has_text="归还图书").get_by_role("button", name="改期")).to_be_hidden()

        reschedule.tap()
        expect(page.get_by_label("新的执行日期")).to_be_visible()

        swim.get_by_role("button", name="更多运动操作").tap()
        expect(swim.get_by_role("button", name="改期", exact=True)).to_be_visible()
        expect(swim.get_by_role("button", name="删除本次运动")).to_be_visible()
        swim.get_by_role("button", name="收起运动操作").tap()
        expect(swim.get_by_role("button", name="改期", exact=True)).to_be_hidden()


if __name__ == "__main__":
    unittest.main()
