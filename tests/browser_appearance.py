import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest


# How much of what is behind a surface shows through it, and whether that is blurred.
SURFACE = """element => {
    const style = getComputedStyle(element)
    const canvas = document.createElement('canvas')
    const context = canvas.getContext('2d')
    context.fillStyle = style.backgroundColor
    context.fillRect(0, 0, 1, 1)
    return { alpha: context.getImageData(0, 0, 1, 1).data[3], blurred: style.backdropFilter.includes('blur(') }
}"""


class AppearanceBrowserTest(BrowserTest):
    page_options = {"viewport": {"width": 1440, "height": 900}, "reduced_motion": "reduce"}

    def test_reading_waits_quietly_then_shows_a_skeleton_an_error_and_a_retry(self):
        page = self.page
        endpoint = f"{self.origin}/api/actions"
        reads = []
        page.route(endpoint, lambda route: reads.append(route))
        with page.expect_request(endpoint):
            page.goto(self.origin, wait_until="domcontentloaded")
        loading = self.region("事项").get_by_text("正在加载…")
        empty = page.get_by_text("今天还没有事项", exact=True)
        expect(loading).to_be_attached()
        expect(empty).to_have_count(0)
        reads[0].fulfill(status=500, json={"error": "读取失败"})
        expect(self.region("事项").get_by_role("alert")).to_contain_text("加载失败，请重试。")
        expect(loading).to_have_count(0)
        page.unroute(endpoint)
        self.button("重试").click()
        expect(empty).to_be_visible()

    def test_glass_stays_on_the_frame_and_off_the_records(self):
        page = self.page
        self.create("actions", title="检查浮层")
        self.go("/")
        self.button("新建", page.get_by_role("banner")).click()
        glass = {
            "header": page.locator("header").first,
            "sidebar": page.locator("aside"),
            "menu": page.locator("[role=menu]"),
        }
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme)
            expect(page.locator("html")).to_have_css("color-scheme", scheme)
            for name, surface in glass.items():
                with self.subTest(scheme=scheme, surface=name):
                    style = surface.evaluate(SURFACE)
                    self.assertTrue(style["blurred"])
                    self.assertLess(style["alpha"], 255)
            with self.subTest(scheme=scheme, surface="panel"):
                panel = page.locator("main section", has_text="检查浮层").first
                self.assertEqual(panel.evaluate(SURFACE), {"alpha": 255, "blurred": False})

        # In a browser that cannot blur, the same surfaces are opaque.
        page.evaluate("""() => {
            const strip = (group) => {
                for (let index = group.cssRules.length - 1; index >= 0; index--) {
                    const rule = group.cssRules[index]
                    if (rule instanceof CSSSupportsRule && rule.conditionText.includes('backdrop-filter')) group.deleteRule(index)
                    else if (rule.cssRules) strip(rule)
                }
            }
            for (const sheet of document.styleSheets) strip(sheet)
        }""")
        for name, surface in glass.items():
            with self.subTest(surface=name, blur=False):
                expect(surface).to_have_css("backdrop-filter", "none")
                self.assertEqual(surface.evaluate(SURFACE)["alpha"], 255)


if __name__ == "__main__":
    unittest.main()
