from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


class DesignSystemBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        self.page, external = local_page(browser, self.origin)
        self.addCleanup(self.assertEqual, external, [])
        self.page.set_viewport_size({"width": 1440, "height": 900})

    def test_tokens_font_and_navigation_geometry(self):
        page = self.page
        page.goto(self.origin)
        expect(page.get_by_role("heading", name="今日计划")).to_be_visible()

        metrics = page.evaluate("""() => {
            const box = (element) => {
                const rect = element.getBoundingClientRect()
                return { x: rect.x, y: rect.y, width: rect.width, height: rect.height, center: rect.x + rect.width / 2 }
            }
            const sidebar = document.querySelector('.sidebar')
            const links = [...document.querySelectorAll('.navigation-link')]
            const icons = links.map((link) => box(link.querySelector('.navigation-icon')))
            const labels = links.map((link) => box(link.querySelector('.navigation-label')))
            const root = getComputedStyle(document.documentElement)
            return {
                fontFamily: getComputedStyle(document.body).fontFamily,
                fontFaces: document.fonts.size,
                ink: root.getPropertyValue('--ink').trim(),
                muted: root.getPropertyValue('--muted').trim(),
                bodyImage: getComputedStyle(document.body).backgroundImage,
                sidebar: box(sidebar),
                navHeights: links.map((link) => box(link).height),
                iconSizes: icons.map((icon) => [icon.width, icon.height]),
                iconCenters: icons.map((icon) => icon.center),
                labelStarts: labels.map((label) => label.x),
                emoji: links.map((link) => link.querySelector('.navigation-icon:not(.app-icon)')?.textContent ?? null),
                activeBackground: getComputedStyle(document.querySelector('.navigation-link.router-link-exact-active')).backgroundColor,
            }
        }""")
        self.assertEqual(metrics["ink"], "#2b2a27")
        self.assertEqual(metrics["muted"], "#65645f")
        # The system stack: no web font is bundled or downloaded.
        self.assertTrue(metrics["fontFamily"].startswith("ui-sans-serif, -apple-system"))
        self.assertEqual(metrics["fontFaces"], 0)
        self.assertEqual(metrics["bodyImage"], "none")
        self.assertAlmostEqual(metrics["sidebar"]["height"], 900, delta=0.5)
        self.assertAlmostEqual(metrics["sidebar"]["width"], 240, delta=0.5)
        self.assertTrue(all(abs(height - 32) < 0.5 for height in metrics["navHeights"]))
        self.assertTrue(all(size == [24, 24] for size in metrics["iconSizes"]))
        self.assertTrue(all(abs(center - 28) < 0.5 for center in metrics["iconCenters"]))
        self.assertTrue(all(abs(start - metrics["labelStarts"][0]) < 0.5 for start in metrics["labelStarts"]))
        # Pages carry emoji; settings, a tool, keeps its line icon.
        self.assertEqual(metrics["emoji"], ["🏠", "✨", "🎯", "💼", "🏃", "💰", "🔁", "📚", "🎨", "🏆", None])
        self.assertNotEqual(metrics["activeBackground"], "rgba(0, 0, 0, 0)")

        page.get_by_role("button", name="收起侧栏").click()
        page.wait_for_timeout(300)
        collapsed = page.evaluate("""() => {
            const box = (element) => element.getBoundingClientRect()
            const center = (element) => { const rect = box(element); return rect.x + rect.width / 2 }
            const links = [...document.querySelectorAll('.navigation-link')]
            return {
                sidebarWidth: box(document.querySelector('.sidebar')).width,
                linkWidths: links.map((link) => box(link).width),
                iconCenters: links.map((link) => center(link.querySelector('.navigation-icon'))),
                toggleCenter: center(document.querySelector('.navigation-toggle')),
                labelWidths: links.map((link) => box(link.querySelector('.navigation-label')).width),
            }
        }""")
        self.assertAlmostEqual(collapsed["sidebarWidth"], 56, delta=0.5)
        self.assertTrue(all(abs(width - 40) < 0.5 for width in collapsed["linkWidths"]))
        self.assertTrue(all(abs(center - 28) < 0.5 for center in collapsed["iconCenters"]))
        self.assertAlmostEqual(collapsed["toggleCenter"], 28, delta=0.5)
        self.assertTrue(all(width <= 1 for width in collapsed["labelWidths"]))

    def test_module_add_buttons_and_link_actions(self):
        page = self.page
        goal = page.request.post(f"{self.origin}/api/annual-goals", data={"title": "可持续的创作生活", "year": 2026})
        self.assertTrue(goal.ok, goal.text())
        month = page.request.post(f"{self.origin}/api/month-goals", data={
            "title": "整理作品", "annualGoalId": goal.json()["id"], "month": "2026-11",
        })
        self.assertTrue(month.ok, month.text())
        page.goto(f"{self.origin}/#/career")
        add = page.get_by_role("button", name="新建项目")
        expect(add).to_be_visible()
        self.assertEqual(add.get_attribute("aria-label"), "新建项目")
        expect(add.locator(".app-icon")).to_have_count(1)
        add.hover()
        self.assertEqual(add.evaluate("element => getComputedStyle(element, '::after').display"), "block")
        self.assertTrue(add.evaluate("element => element.getBoundingClientRect().width <= 40"))

        page.goto(f"{self.origin}/#/annual-plan?year=2026&goal={goal.json()['id']}&month={month.json()['id']}")
        link = page.get_by_role("link", name="安排练习")
        self.assertEqual(link.evaluate("element => getComputedStyle(element).textDecorationLine"), "none")
        expect(link.locator(".app-icon")).to_have_count(2)
        before = link.evaluate("element => getComputedStyle(element).backgroundColor")
        link.hover()
        page.wait_for_timeout(200)
        after = link.evaluate("element => getComputedStyle(element).backgroundColor")
        self.assertNotEqual(before, after)

    def test_home_bento_uses_varied_spans_and_stays_within_viewport(self):
        page = self.page
        for resource, fields in (
            ("annual-goals", {"title": "摄影练习", "year": TODAY.year}),
            ("career-contacts", {"name": "田老师", "nextDate": "2026-11-30"}),
            ("health-records", {"kind": "weight", "date": str(TODAY), "value": 7030}),
        ):
            response = page.request.post(f"{self.origin}/api/{resource}", data=fields)
            self.assertTrue(response.ok, response.text())
        page.goto(self.origin)
        expect(page.get_by_role("region", name="今日事项")).to_be_visible()
        expect(page.locator('[data-module="career"]')).to_be_visible()
        layout = page.evaluate("""() => {
            const box = (selector) => document.querySelector(selector).getBoundingClientRect()
            const annual = box('[data-module="annual-plan"]')
            const career = box('[data-module="career"]')
            const day = box('.day-panel')
            const summaries = box('.home-summaries')
            return {
                annual: { y: annual.y, width: annual.width },
                career: { y: career.y, width: career.width },
                day: { left: day.left, right: day.right },
                summaries: { left: summaries.left, right: summaries.right },
                scroll: document.documentElement.scrollWidth,
                viewport: document.documentElement.clientWidth,
            }
        }""")
        self.assertEqual(layout["annual"]["y"], layout["career"]["y"])
        self.assertGreater(layout["annual"]["width"], layout["career"]["width"] * 1.5)
        self.assertEqual(layout["day"], layout["summaries"])
        self.assertEqual(layout["scroll"], layout["viewport"])

        for width, height in ((1920, 1080), (1280, 800), (1024, 768), (768, 900), (390, 844), (320, 720)):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_timeout(250)
                self.assertEqual(
                    page.evaluate("document.documentElement.scrollWidth"),
                    page.evaluate("document.documentElement.clientWidth"),
                )

    def test_shared_spacing_and_radius_scale(self):
        page = self.page
        page.goto(self.origin)
        expect(page.locator(".day-panel")).to_be_visible()
        metrics = page.evaluate("""() => {
            const values = {}
            const style = getComputedStyle(document.querySelector('.day-panel'))
            values.panelRadius = parseFloat(style.borderTopLeftRadius)
            values.panelPadding = parseFloat(getComputedStyle(document.querySelector('.day-panel')).paddingTop)
            values.headerGap = parseFloat(getComputedStyle(document.querySelector('.brand')).gap)
            values.navGap = parseFloat(getComputedStyle(document.querySelector('.sidebar nav')).gap)
            values.buttonHeight = parseFloat(getComputedStyle(document.querySelector('.primary-button')).height)
            return values
        }""")
        for name, value in metrics.items():
            with self.subTest(metric=name):
                self.assertEqual(value % 4, 0, name)


if __name__ == "__main__":
    unittest.main()
