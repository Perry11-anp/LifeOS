import unittest

from playwright.sync_api import expect

from e2e_support import PHONE, BrowserTest


PAGES = [
    "/", "/journal", "/dreams", "/annual-plan", "/career", "/health", "/wealth", "/practice", "/learning", "/hobbies", "/moments",
    "/settings", "/more",
]
DESKTOP = {"viewport": {"width": 1440, "height": 900}}

# The distances an element sets that are not a multiple of 6px. `auto` margins and text only for screen readers do not count.
OFF_GRID = """() => {
    const properties = ['padding-top', 'padding-right', 'padding-bottom', 'padding-left', 'margin-top', 'margin-right',
        'margin-bottom', 'margin-left', 'row-gap', 'column-gap']
    const found = new Set()
    for (const element of document.querySelectorAll('body *')) {
        if (element.closest('svg, .sr-only') || !element.getClientRects().length) continue
        const set = element.computedStyleMap()
        for (const property of properties) {
            if (String(set.get(property)) === 'auto') continue
            const value = parseFloat(getComputedStyle(element).getPropertyValue(property))
            if (value && Math.abs(value / 6 - Math.round(value / 6)) > 0.01) found.add(`${property} ${value}: ${element.className}`)
        }
    }
    return [...found]
}"""

# Rounded boxes that sit in the corner of another one, with the same distance to both edges: the radii have to differ by
# that distance. Pills and circles are concentric with anything.
UNEVEN_CORNERS = """() => {
    const radius = (element) => parseFloat(getComputedStyle(element).borderTopLeftRadius)
    const rounded = [...document.querySelectorAll('body *')].filter((element) => {
        const { width, height } = element.getBoundingClientRect()
        return width && height && !element.closest('svg, .sr-only') && radius(element) && radius(element) * 2 < Math.min(width, height)
    })
    const found = [], pairs = []
    for (const inner of rounded) {
        const outer = rounded.filter((element) => element !== inner && element.contains(inner)).at(-1)
        if (!outer) continue
        const [a, b] = [outer.getBoundingClientRect(), inner.getBoundingClientRect()]
        const [x, y] = [b.left - a.left, b.top - a.top]
        if (Math.abs(x - y) > 1.5 || x > radius(outer)) continue
        pairs.push(outer.className)
        if (Math.abs(radius(outer) - x - radius(inner)) > 1.5) found.push([outer.className, radius(outer), x, inner.className, radius(inner)])
    }
    return { found, pairs: pairs.length }
}"""


class DesignSystemBrowserTest(BrowserTest):
    page_options = DESKTOP

    def fill(self):
        day = "2026-11-22"
        self.create("actions", title="整理照片")
        dream = self.create("dreams", title="持续创作", reason="记录生活")
        goal = self.create("annual-goals", title="完成五首曲子", year=2026, dreamId=dream, unit="首", target=5, achieved=2, criteria="能完整演奏")
        month = self.create("month-goals", annualGoalId=goal, month="2026-11", title="练熟第三首")
        self.create("actions", title="练习副歌", kind="plan", date=day, monthGoalId=month)
        project = self.create("career-projects", name="作品集", nextStep="挑选作品", actionDate=day)
        self.create("career-todos", projectId=project, title="压缩图片")
        self.create("career-contacts", name="田老师", nextDate=day)
        self.create("health-schedules", name="跑步", startsOn=day, intervalDays=7)
        self.create("health-records", kind="weight", date="2026-11-20", value=7100)
        self.create("health-records", kind="weight", date=day, value=7000)
        self.create("wealth-items", name="储蓄", kind="asset")
        self.create("actions", title="慢速音阶", kind="practice", date=day, skillId=self.create("skills", name="钢琴"))
        direction = self.create("learning-directions", name="统计学")
        self.create("learning-resources", directionId=direction, name="统计学习导论", kind="book", status="active")
        hobby = self.create("hobbies", name="绘画")
        self.create("hobby-entries", hobbyId=hobby, name="窗边", kind="work", date=day, notes="第一张水彩")
        self.create("moments", title="第一次办展", year=2026, significance="有人为一张照片停下来")
        self.create("journal-entries", date="2026-10-31", feeling="期待")
        self.create("journal-entries", date=day, feeling="踏实", wins="写完总结\n跑了三公里", other="回家路上看到晚霞")

    def visit(self, page, path):
        page.goto(f"{self.origin}/#{path}")
        expect(page.get_by_role("main").get_by_role("heading").first).to_be_visible()
        expect(page.locator(".animate-pulse")).to_have_count(0)

    def test_every_distance_is_a_multiple_of_6px(self):
        self.fill()
        for size, options in (("desktop", DESKTOP), ("phone", PHONE)):
            page = self.open_page(reduced_motion="reduce", **options)
            for path in PAGES:
                with self.subTest(size=size, path=path):
                    self.visit(page, path)
                    self.assertEqual(page.evaluate(OFF_GRID), [])

    def test_nested_corners_share_their_centre(self):
        self.fill()
        for size, options in (("desktop", DESKTOP), ("phone", PHONE)):
            page = self.open_page(reduced_motion="reduce", **options)
            compared = 0
            for path in PAGES:
                with self.subTest(size=size, path=path):
                    self.visit(page, path)
                    corners = page.evaluate(UNEVEN_CORNERS)
                    self.assertEqual(corners["found"], [])
                    compared += corners["pairs"]
            with self.subTest(size=size, path="menu"):
                self.visit(page, "/annual-plan")
                page.get_by_role("combobox").first.click()
                expect(page.get_by_role("option").first).to_be_visible()
                corners = page.evaluate(UNEVEN_CORNERS)
                self.assertEqual(corners["found"], [])
                compared += corners["pairs"]
            self.assertGreater(compared, 0, size)

    def test_radii_grow_by_the_padding_around_them(self):
        measure = """() => {
            const style = getComputedStyle(document.documentElement)
            const probe = document.body.appendChild(document.createElement('i'))
            const size = (name) => (probe.style.paddingTop = `var(${name})`, parseFloat(getComputedStyle(probe).paddingTop))
            const names = ['unit', 'radius-control', 'radius-popover', 'popover-padding', 'radius-card', 'card-padding', 'radius-panel', 'panel-padding', 'radius-row', 'row-bleed']
            const sizes = Object.fromEntries(names.map((name) => [name, size(`--${name}`)]))
            probe.remove()
            return sizes
        }"""
        for size, options in (("desktop", DESKTOP), ("phone", PHONE)):
            with self.subTest(size=size):
                sizes = self.open_page("/", **options).evaluate(measure)
                self.assertEqual(sizes["unit"], 6)
                for box in ("popover", "card", "panel"):
                    self.assertEqual(sizes[f"radius-{box}"], sizes["radius-control"] + sizes[f"{box}-padding"], box)
                # The highlight of a row stops 12px from the edge of its panel.
                self.assertEqual(sizes["panel-padding"] - sizes["row-bleed"], 12)
                self.assertEqual(sizes["radius-row"], sizes["radius-panel"] - 12)

    def test_corners_are_continuous_and_pills_stay_round(self):
        self.go("/")
        shape = "element => getComputedStyle(element).getPropertyValue('corner-top-left-shape')"
        panel = self.region("事项")
        expect(panel).to_be_visible()
        if not self.page.evaluate("CSS.supports('corner-shape', 'superellipse(1.25)')"):
            self.skipTest("This browser only draws round corners.")
        self.assertEqual(panel.evaluate(shape), "superellipse(1.25)")
        self.assertIn(self.page.locator("header .rounded-full").first.evaluate(shape), ("round", "superellipse(1)"))


if __name__ == "__main__":
    unittest.main()
