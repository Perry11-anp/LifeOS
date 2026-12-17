from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)
DESKTOP_VIEWPORTS = ((1920, 1080), (1440, 900), (1024, 768), (768, 1024))
PHONE_VIEWPORTS = ((390, 844), (375, 812))
MORE_DESTINATIONS = {
    "人生理想": "/dreams",
    "事业发展": "/career",
    "财富管理": "/wealth",
    "刻意练习": "/practice",
    "终身学习": "/learning",
    "兴趣爱好": "/hobbies",
    "重要时刻": "/moments",
    "数据与设置": "/settings",
}


class ResponsiveNavigationBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        self.browser = self.enterContext(isolated_browser())

    def open_page(self, width, height, **context_options):
        page, external = local_page(
            self.browser, self.origin, viewport={"width": width, "height": height},
            reduced_motion="reduce", **context_options,
        )
        self.addCleanup(self.assertEqual, external, [])
        page.goto(self.origin)
        expect(page.get_by_role("heading", name="今日计划", exact=True)).to_be_visible()
        return page

    def assert_page_fits(self, page):
        self.assertEqual(
            page.evaluate("document.documentElement.scrollWidth"),
            page.evaluate("document.documentElement.clientWidth"),
        )

    def assert_touch_target(self, control):
        expect(control).to_be_visible()
        bounds = control.bounding_box()
        self.assertGreaterEqual(bounds["width"], 44)
        self.assertGreaterEqual(bounds["height"], 44)

    def assert_sidebar(self, page, expanded, overlay=False):
        sidebar = page.locator(".sidebar")
        toggle = page.locator('button[aria-controls="main-navigation"]')
        navigation = page.get_by_role("navigation", name="主导航")
        sidebar_width = 240 if expanded else 56
        # Below 1024px the open sidebar floats over the page, which keeps the rail's lane.
        lane_start = 56 if overlay else sidebar_width
        expect(toggle).to_have_attribute("aria-expanded", str(expanded).lower())
        expect(navigation).to_be_visible()
        expect(sidebar).to_have_css("width", f"{sidebar_width}px")
        viewport = page.evaluate("document.documentElement.clientWidth")
        lane = page.locator(".app-main").bounding_box()
        self.assertAlmostEqual(lane["x"], lane_start, delta=0.5)
        self.assertAlmostEqual(lane["width"], viewport - lane_start, delta=0.5)
        # The page column holds at most 1200px of content plus its padding, centred in the lane.
        padding = 96 if viewport >= 1024 else 24
        expected_width = min(viewport - lane_start, 1200 + 2 * padding)
        workspace = page.locator("main.workspace").bounding_box()
        self.assertAlmostEqual(workspace["width"], expected_width, delta=0.5)
        self.assertAlmostEqual(workspace["x"], lane_start + (viewport - lane_start - expected_width) / 2, delta=0.5)
        self.assert_page_fits(page)

    def test_desktop_defaults_match_viewport_and_workspace(self):
        page = self.open_page(*DESKTOP_VIEWPORTS[0])
        for width, height in DESKTOP_VIEWPORTS:
            with self.subTest(width=width, height=height):
                page.set_viewport_size({"width": width, "height": height})
                self.assert_sidebar(page, expanded=width >= 1024)
                navigation = page.get_by_role("navigation", name="主导航")
                navigation.get_by_role("link", name="年度计划", exact=True).click()
                expect(page).to_have_url(f"{self.origin}/#/annual-plan")
                expect(page.get_by_role("heading", name="年度计划", exact=True, level=1)).to_be_visible()
                self.assert_page_fits(page)
                navigation.get_by_role("link", name="首页总览", exact=True).click()
                expect(page).to_have_url(f"{self.origin}/#/")

        for width, expanded in ((1023, False), (1024, True)):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 900})
                self.assert_sidebar(page, expanded)

    def test_desktop_sidebar_preference_survives_reload_and_resize(self):
        page = self.open_page(1440, 900)
        self.assert_sidebar(page, expanded=True)
        page.get_by_role("button", name="收起侧栏").click()
        page.reload()
        self.assert_sidebar(page, expanded=False)

        page.set_viewport_size({"width": 1024, "height": 768})
        page.get_by_role("button", name="展开侧栏").click()
        page.reload()
        self.assert_sidebar(page, expanded=True)

        # A tablet keeps the rail and opens the sidebar over the page for the moment only.
        page.set_viewport_size({"width": 768, "height": 1024})
        self.assert_sidebar(page, expanded=False)
        page.get_by_role("button", name="展开侧栏").click()
        self.assert_sidebar(page, expanded=True, overlay=True)
        page.keyboard.press("Escape")
        self.assert_sidebar(page, expanded=False)
        expect(page.get_by_role("button", name="展开侧栏")).to_be_focused()
        page.get_by_role("button", name="展开侧栏").click()
        page.get_by_role("navigation", name="主导航").get_by_role("link", name="健康管理", exact=True).click()
        expect(page.get_by_role("heading", name="健康管理", exact=True, level=1)).to_be_visible()
        self.assert_sidebar(page, expanded=False)
        page.reload()
        self.assert_sidebar(page, expanded=False)

        page.set_viewport_size({"width": 1440, "height": 900})
        self.assert_sidebar(page, expanded=True)

    def test_skip_link_and_page_changes_move_focus_to_the_content(self):
        page = self.open_page(1440, 900)
        page.keyboard.press("Tab")
        skip = page.get_by_role("button", name="跳到正文", exact=True)
        expect(skip).to_be_focused()
        self.assertGreater(skip.bounding_box()["width"], 40)
        page.keyboard.press("Enter")
        expect(page.locator("main#main-content")).to_be_focused()

        location = page.get_by_role("navigation", name="当前位置")
        expect(location).to_have_text("🏠 首页总览")
        navigation = page.get_by_role("navigation", name="主导航")
        navigation.get_by_role("link", name="年度计划", exact=True).press("Enter")
        expect(page.get_by_role("heading", name="年度计划", exact=True, level=1)).to_be_focused()
        expect(location).to_have_text("🎯 年度计划")
        expect(location.locator('[aria-current="page"]')).to_have_count(1)

        # Opening a page from a link inside the content also lands on the new title once that link is gone.
        navigation.get_by_role("link", name="首页总览", exact=True).click()
        expect(page.get_by_role("heading", name="今日计划", exact=True, level=1)).to_be_focused()

    def test_phone_tabs_safe_area_and_home_layout(self):
        for width, height in PHONE_VIEWPORTS:
            with self.subTest(width=width, height=height):
                page = self.open_page(width, height, is_mobile=True, has_touch=True)
                self.assertEqual(page.evaluate("window.innerWidth"), width)
                self.assertTrue(page.evaluate("matchMedia('(hover: none)').matches"))
                self.assertIn("viewport-fit=cover", page.locator('meta[name="viewport"]').get_attribute("content"))
                expect(page.locator(".sidebar")).to_be_hidden()
                expect(page.locator('button[aria-controls="main-navigation"]')).to_be_hidden()

                tabs = page.get_by_role("navigation", name="底部导航")
                plus = tabs.get_by_role("button", name="新建", exact=True)
                expect(tabs.get_by_role("link")).to_have_text(["首页", "计划", "健康", "更多"])
                for control in tabs.get_by_role("link").all() + [plus]:
                    self.assert_touch_target(control)
                plus_box = plus.bounding_box()
                self.assertAlmostEqual(plus_box["x"] + plus_box["width"] / 2, width / 2, delta=1)
                for control in (
                    page.get_by_label("查看日期", exact=True),
                    page.get_by_role("button", name="板块入口", exact=True),
                    page.get_by_role("textbox", name="事项名称", exact=True),
                    page.get_by_role("button", name="添加事项", exact=True),
                ):
                    self.assert_touch_target(control)

                initial_bar = tabs.bounding_box()
                page.evaluate("document.documentElement.style.setProperty('--safe-area-bottom', '34px')")
                expect(tabs).to_have_css("height", f"{initial_bar['height'] + 34:g}px")
                inset_bar = tabs.bounding_box()
                self.assertAlmostEqual(inset_bar["height"] - initial_bar["height"], 34, delta=1)
                self.assertAlmostEqual(inset_bar["y"] + inset_bar["height"], height, delta=1)
                for control in tabs.get_by_role("link").all() + [plus]:
                    bounds = control.bounding_box()
                    self.assertLessEqual(bounds["y"] + bounds["height"], height - 34)
                last_card = page.locator(".summary-card").last
                expect(last_card).to_be_visible()
                cards = page.locator(".summary-card")
                self.assertEqual(cards.first.bounding_box()["width"], last_card.bounding_box()["width"])
                self.assertLess(cards.first.bounding_box()["y"], cards.nth(1).bounding_box()["y"])
                page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
                last_box = last_card.bounding_box()
                self.assertLessEqual(last_box["y"] + last_box["height"], inset_bar["y"] + 0.5)
                self.assert_page_fits(page)

                for label, path, heading in (("计划", "/annual-plan", "年度计划"), ("健康", "/health", "健康管理")):
                    tab = tabs.get_by_role("link", name=label, exact=True)
                    tab.tap()
                    expect(page).to_have_url(f"{self.origin}/#{path}")
                    expect(page.get_by_role("heading", name=heading, exact=True, level=1)).to_be_visible()
                    expect(tab).to_have_attribute("aria-current", "page")
                    self.assert_page_fits(page)

                more = tabs.get_by_role("link", name="更多", exact=True)
                more.tap()
                expect(page.get_by_role("heading", name="更多", exact=True, level=1)).to_be_visible()
                expect(more).to_have_attribute("aria-current", "page")
                destinations = page.get_by_role("navigation", name="更多功能")
                expect(destinations.get_by_role("link")).to_contain_text(list(MORE_DESTINATIONS))
                for label, path in MORE_DESTINATIONS.items():
                    destination = destinations.get_by_role("link", name=label, exact=True)
                    self.assert_touch_target(destination)
                    expect(destination).to_have_attribute("href", f"#{path}")
                destinations.get_by_role("link", name="数据与设置", exact=True).tap()
                expect(page).to_have_url(f"{self.origin}/#/settings")
                expect(page.get_by_role("heading", name="数据与设置", exact=True, level=1)).to_be_visible()
                tabs.get_by_role("link", name="首页", exact=True).tap()
                expect(page.get_by_role("heading", name="今日计划", exact=True)).to_be_visible()

    def test_phone_boundary_restores_desktop_sidebar_choice(self):
        page = self.open_page(768, 1024)
        page.get_by_role("button", name="展开侧栏").click()
        self.assert_sidebar(page, expanded=True, overlay=True)
        toggle = page.get_by_role("button", name="收起侧栏")
        toggle.focus()
        tabs = page.get_by_role("navigation", name="底部导航")
        expect(tabs).to_be_hidden()

        page.set_viewport_size({"width": 767, "height": 1024})
        expect(page.locator(".sidebar")).to_be_hidden()
        expect(tabs).to_be_visible()
        expect(tabs.get_by_role("link", name="首页", exact=True)).to_be_focused()
        self.assert_page_fits(page)

        page.set_viewport_size({"width": 768, "height": 1024})
        expect(tabs).to_be_hidden()
        self.assert_sidebar(page, expanded=True, overlay=True)
        expect(toggle).to_be_focused()

    def test_phone_plus_opens_and_saves_existing_forms(self):
        for width, height in PHONE_VIEWPORTS:
            with self.subTest(width=width, height=height):
                page = self.open_page(width, height, is_mobile=True, has_touch=True)
                tabs = page.get_by_role("navigation", name="底部导航")
                plus = tabs.get_by_role("button", name="新建", exact=True)
                sheet = page.get_by_role("dialog", name="新建", exact=True)
                page.evaluate("document.documentElement.style.setProperty('--safe-area-bottom', '34px')")

                def select_action(label):
                    plus.tap()
                    expect(sheet).to_be_visible()
                    option = sheet.get_by_text(label, exact=True)
                    expect(option).to_be_visible()
                    option.tap()
                    expect(sheet).to_be_hidden()

                plus.tap()
                expect(sheet).to_be_visible()
                sheet_controls = sheet.get_by_role("button").all() + sheet.get_by_role("link").all()
                self.assertEqual(len(sheet_controls), 5)
                for control in sheet_controls:
                    self.assert_touch_target(control)
                    bounds = control.bounding_box()
                    self.assertLessEqual(bounds["y"] + bounds["height"], height - 34)
                sheet_box = sheet.bounding_box()
                self.assertAlmostEqual(sheet_box["y"] + sheet_box["height"], height, delta=1)
                self.assertLessEqual(sheet_box["width"], width)
                sheet.get_by_role("button", name="关闭新建", exact=True).tap()
                expect(sheet).to_be_hidden()

                tabs.get_by_role("link", name="计划", exact=True).tap()
                select_action("新增事项")
                action = f"手机事项 {width}"
                draft = page.get_by_role("textbox", name="事项名称", exact=True)
                expect(page.get_by_role("form", name="新增事项")).to_be_focused()
                draft.fill(action)
                page.get_by_role("button", name="添加事项", exact=True).tap()
                expect(page.get_by_role("checkbox", name=f"为「{action}」标记完成")).to_be_visible()
                completion_target = page.locator(".action-row").filter(has_text=action).locator(".action-completion")
                self.assert_touch_target(completion_target)
                completion_target.tap(position={"x": 3, "y": 3})
                expect(completion_target.get_by_role("checkbox")).to_be_checked()

                select_action("新建年度目标")
                goal = f"手机目标 {width}"
                page.get_by_label("年度目标名称", exact=True).fill(goal)
                page.get_by_role("button", name="保存年度目标", exact=True).tap()
                expect(page.get_by_role("heading", name=goal, exact=True)).to_be_visible()
                page.wait_for_url(lambda url: "goal=" in url and "year=" in url)
                goal_url = page.url
                select_action("新建年度目标")
                goal_composer = page.get_by_role("region", name="新建年度目标", exact=True)
                expect(goal_composer).to_be_focused()
                expect(page).to_have_url(goal_url)
                goal_composer.get_by_role("button", name="取消", exact=True).tap()
                expect(goal_composer).to_be_hidden()

                select_action("添加健康记录")
                record_form = page.get_by_role("form", name="健康数据")
                record_form.get_by_label("体重（公斤）", exact=True).fill("68.5")
                record_form.get_by_role("button", name="保存健康记录", exact=True).tap()
                expect(record_form).to_be_hidden()
                expect(page.get_by_role("list", name="健康记录历史")).to_contain_text("68.5")

                select_action("记录重要时刻")
                moment = f"手机时刻 {width}"
                page.get_by_label("时刻名称", exact=True).fill(moment)
                page.get_by_role("button", name="保存时刻", exact=True).tap()
                expect(page.get_by_role("heading", name=moment, exact=True)).to_be_visible()
                self.assert_page_fits(page)

                tabs.get_by_role("link", name="首页", exact=True).tap()
                plan_date = page.get_by_label("查看日期", exact=True)
                plan_date.fill((TODAY - timedelta(days=1)).isoformat())
                expect(page.get_by_role("heading", name="每日计划", exact=True)).to_be_visible()
                select_action("新增事项")
                expect(page.get_by_role("form", name="新增事项")).to_be_focused()
                expect(plan_date).to_have_value(TODAY.isoformat())
