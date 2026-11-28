from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)
SURFACE_STYLE = """element => {
    const style = getComputedStyle(element)
    const canvas = document.createElement('canvas')
    const context = canvas.getContext('2d')
    context.fillStyle = style.backgroundColor
    context.fillRect(0, 0, 1, 1)
    return {
        alpha: context.getImageData(0, 0, 1, 1).data[3],
        backdrop: style.backdropFilter || style.webkitBackdropFilter || 'none',
    }
}"""


class AppearanceBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        self.page, external = local_page(browser, self.origin)
        self.addCleanup(self.assertEqual, external, [])

    def test_home_read_shows_loading_error_and_empty_after_retry(self):
        page = self.page
        endpoint = f"{self.origin}/api/actions"
        reads = []
        page.route(endpoint, lambda route: reads.append(route))
        with page.expect_request(endpoint):
            page.goto(self.origin, wait_until="domcontentloaded")

        loading = page.get_by_role("status").filter(has_text="正在读取计划")
        empty = page.get_by_text("今天还没有事项。", exact=True)
        expect(loading).to_be_visible()
        expect(empty).to_be_hidden()
        reads[0].fulfill(status=500, json={"error": "读取失败"})
        expect(page.get_by_role("alert")).to_have_text("计划加载失败，请重试。")
        expect(loading).to_be_hidden()

        page.unroute(endpoint)
        page.get_by_role("button", name="重新加载", exact=True).click()
        expect(empty).to_be_visible()
        expect(page.get_by_role("alert")).to_be_hidden()

    def test_add_action_via_enter_respects_disabled_states(self):
        page = self.page
        page.goto(self.origin)
        draft = page.get_by_role("textbox", name="事项名称")
        add = page.get_by_role("button", name="添加事项", exact=True)
        expect(add).to_be_disabled()
        draft.fill("   ")
        expect(add).to_be_disabled()
        draft.fill("整理会议笔记")
        expect(add).to_be_enabled()

        endpoint = f"{self.origin}/api/actions"
        writes = []
        page.route(endpoint, lambda route: writes.append(route))
        with page.expect_request(endpoint):
            draft.press("Enter")

        expect(page.get_by_role("button", name="正在添加…")).to_be_disabled()
        expect(draft).not_to_be_editable()
        draft.press("Enter")
        writes[0].continue_()
        expect(page.get_by_role("checkbox", name="为「整理会议笔记」标记完成")).to_have_count(1)
        expect(draft).to_be_empty()
        expect(add).to_be_disabled()
        self.assertEqual(len(writes), 1)

    def test_mobile_navigation_is_keyboard_accessible(self):
        page = self.page
        page.set_viewport_size({"width": 390, "height": 720})
        page.goto(self.origin)
        toggle = page.get_by_role("button", name="主导航")
        nav = page.get_by_role("navigation", name="主导航")
        expect(toggle).to_have_attribute("aria-expanded", "false")
        expect(nav).to_be_hidden()

        page.get_by_role("link", name="LifeOS 首页").focus()
        page.keyboard.press("Tab")
        expect(toggle).to_be_focused()
        self.assertTrue(toggle.evaluate("""element => {
            const style = getComputedStyle(element)
            return element.matches(':focus-visible') && style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) > 0
        }"""))
        page.keyboard.press("Enter")
        expect(toggle).to_have_attribute("aria-expanded", "true")
        expect(nav).to_be_visible()
        expect(page.locator("main.workspace")).to_have_attribute("inert", "")
        if page.evaluate("CSS.supports('backdrop-filter', 'blur(1px)')"):
            self.assertIn("blur(", page.locator(".sidebar").evaluate(SURFACE_STYLE)["backdrop"])

        page.keyboard.press("Tab")
        expect(nav.get_by_role("link", name="首页总览")).to_be_focused()
        page.keyboard.press("Tab")
        dreams = nav.get_by_role("link", name="人生理想")
        expect(dreams).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="人生理想", exact=True, level=1)).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded", "false")
        expect(nav).to_be_hidden()
        expect(toggle).to_be_focused()
        toggle.press("Enter")
        expect(dreams).to_have_attribute("aria-current", "page")

        dreams.focus()
        page.keyboard.press("Escape")
        expect(nav).to_be_hidden()
        expect(toggle).to_be_focused()
        toggle.click()
        page.locator(".navigation-backdrop").click(position={"x": 365, "y": 20})
        expect(nav).to_be_hidden()
        expect(toggle).to_be_focused()
        expect(page.locator("main.workspace")).not_to_have_attribute("inert", "")

    def test_desktop_sidebar_expands_workspace_and_preserves_draft(self):
        page = self.page
        page.set_viewport_size({"width": 1440, "height": 900})
        page.goto(self.origin)
        toggle = page.locator('button[aria-controls="main-navigation"]')
        nav = page.get_by_role("navigation", name="主导航")
        sidebar = page.locator(".sidebar")
        workspace = page.locator("main.workspace")
        draft = page.get_by_role("textbox", name="事项名称")
        draft.fill("侧栏切换时保留的草稿")

        expect(toggle).to_have_attribute("aria-expanded", "true")
        expect(toggle).to_have_text("收起侧栏")
        expect(nav).to_be_visible()
        self.assertAlmostEqual(sidebar.bounding_box()["width"], 216, delta=0.5)
        expanded_nav = workspace.bounding_box()
        self.assertAlmostEqual(expanded_nav["x"], 216, delta=0.5)
        toggle.click()
        expect(toggle).to_have_attribute("aria-expanded", "false")
        expect(toggle).to_have_text("展开侧栏")
        expect(nav).to_be_visible()
        page.wait_for_timeout(300)
        collapsed_sidebar = sidebar.bounding_box()
        self.assertAlmostEqual(collapsed_sidebar["width"], 64, delta=0.5)
        collapsed_nav = workspace.bounding_box()
        self.assertLess(collapsed_nav["x"], expanded_nav["x"])
        self.assertGreater(collapsed_nav["width"], expanded_nav["width"])
        self.assertGreaterEqual(collapsed_nav["x"], 64)
        self.assertLess(collapsed_nav["x"], 64 + 16)
        self.assertLessEqual(
            collapsed_nav["width"],
            page.evaluate("document.documentElement.clientWidth") - 64,
        )
        icon_center = page.locator(".navigation-link .app-icon").first.evaluate(
            "element => { const box = element.getBoundingClientRect(); return box.x + box.width / 2 }"
        )
        self.assertAlmostEqual(icon_center, 32, delta=0.5)
        expect(draft).to_have_value("侧栏切换时保留的草稿")

        page.set_viewport_size({"width": 390, "height": 720})
        toggle.click()
        expect(nav).to_be_visible()
        page.set_viewport_size({"width": 1440, "height": 900})
        expect(nav).to_be_visible()
        toggle.click()
        expect(nav).to_be_visible()
        page.wait_for_timeout(300)
        self.assertEqual(workspace.bounding_box(), expanded_nav)
        expect(draft).to_have_value("侧栏切换时保留的草稿")

    def test_decorative_glass_keeps_daily_work_surfaces_opaque(self):
        page = self.page
        page.goto(self.origin)
        page.get_by_role("textbox", name="事项名称").fill("检查删除浮层")
        page.get_by_role("button", name="添加事项").click()
        page.get_by_role("button", name="删除事项").click()
        expect(page.get_by_role("alertdialog")).to_be_visible()
        decorative = (".sidebar", ".summary-card", ".record-delete-dialog")
        work = (".panel.day-panel", ".panel.home-shortcuts")
        can_blur = page.evaluate("""() => (
            CSS.supports('backdrop-filter', 'blur(1px)') || CSS.supports('-webkit-backdrop-filter', 'blur(1px)')
        )""")

        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme)
            with self.subTest(scheme=scheme):
                expect(page.locator(":root")).to_have_css("color-scheme", "light")
                for selector in decorative:
                    style = page.locator(selector).first.evaluate(SURFACE_STYLE)
                    if can_blur:
                        self.assertIn("blur(", style["backdrop"], selector)
                        self.assertGreater(style["alpha"], 0, selector)
                        self.assertLess(style["alpha"], 255, selector)
                    else:
                        self.assertEqual(style, {"alpha": 255, "backdrop": "none"}, selector)
                for selector in work:
                    style = page.locator(selector).evaluate(SURFACE_STYLE)
                    self.assertEqual(style, {"alpha": 255, "backdrop": "none"}, selector)

        # Leave the base styles in place and remove only the feature-gated enhancement.
        page.evaluate("""() => {
            function removeBackdropQueries(group) {
                for (let index = group.cssRules.length - 1; index >= 0; index--) {
                    const rule = group.cssRules[index]
                    if (rule instanceof CSSSupportsRule && rule.conditionText.includes('backdrop-filter')) {
                        group.deleteRule(index)
                    } else if (rule instanceof CSSGroupingRule) {
                        removeBackdropQueries(rule)
                    }
                }
            }
            for (const sheet of document.styleSheets) removeBackdropQueries(sheet)
        }""")
        for selector in decorative:
            style = page.locator(selector).first.evaluate(SURFACE_STYLE)
            self.assertEqual(style, {"alpha": 255, "backdrop": "none"}, selector)

    def test_work_surfaces_fit_narrow_viewports(self):
        page = self.page
        routes = (
            ("/", "事项"),
            ("/annual-plan", "2026 年目标"),
            ("/wealth", "全年盘点表"),
            ("/settings", "备份与恢复"),
        )
        for width in (320, 701):
            page.set_viewport_size({"width": width, "height": 720})
            for route, heading in routes:
                with self.subTest(width=width, route=route):
                    page.goto(f"{self.origin}/#{route}")
                    expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
                    layout = page.evaluate("""() => ({
                        document: document.documentElement.scrollWidth,
                        viewport: document.documentElement.clientWidth,
                    })""")
                    self.assertLessEqual(layout["document"], layout["viewport"])
