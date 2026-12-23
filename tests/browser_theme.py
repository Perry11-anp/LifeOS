import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest


DARK_CANVAS, LIGHT_CANVAS = "rgb(17, 17, 19)", "rgb(242, 242, 244)"
ACCENTS = ["green", "teal", "blue", "purple", "amber", "graphite"]
# Paints each token on a throwaway element, over the page it lies on, and returns the WCAG contrast of every pair.
CONTRAST = """pairs => {
    const canvas = document.createElement('canvas')
    const context = canvas.getContext('2d', { willReadFrequently: true })
    const probe = document.body.appendChild(document.createElement('i'))
    const paint = (...tokens) => {
        context.clearRect(0, 0, 1, 1)
        for (const token of tokens) {
            probe.style.color = `var(${token})`
            context.fillStyle = getComputedStyle(probe).color
            context.fillRect(0, 0, 1, 1)
        }
        const [r, g, b] = [...context.getImageData(0, 0, 1, 1).data].map((value) => {
            const c = value / 255
            return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
        })
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    }
    const result = {}
    for (const [text, ...surface] of pairs) {
        const [a, b] = [paint(...surface, text), paint(...surface)]
        result[`${text} on ${surface.join(' over ')}`] = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
    }
    probe.remove()
    return result
}"""


class ThemeBrowserTest(BrowserTest):
    page_options = {"color_scheme": "light"}

    def setUp(self):
        super().setUp()
        self.root = self.page.locator("html")

    def choice(self, group, name):
        return self.page.get_by_role("radiogroup", name=group).get_by_role("radio", name=name, exact=True)

    def test_appearance_follows_the_system_until_a_choice_is_saved(self):
        page = self.page
        page.emulate_media(color_scheme="dark")
        self.go("/settings")
        for scheme, canvas in (("dark", DARK_CANVAS), ("light", LIGHT_CANVAS), ("dark", DARK_CANVAS)):
            page.emulate_media(color_scheme=scheme)
            expect(self.root).to_have_attribute("data-theme", scheme)
            expect(self.root).to_have_css("background-color", canvas)
            expect(self.root).to_have_css("color-scheme", scheme)
        bar = page.locator('meta[name="theme-color"]').first
        expect(self.choice("外观模式", "跟随系统")).to_be_checked()
        self.choice("外观模式", "浅色").check()
        expect(self.root).to_have_attribute("data-theme", "light")
        expect(bar).to_have_attribute("content", "#f2f2f4")
        page.reload()
        expect(self.root).to_have_attribute("data-theme", "light")
        expect(self.choice("外观模式", "浅色")).to_be_checked()
        page.emulate_media(color_scheme="light")
        self.choice("外观模式", "深色").check()
        expect(self.root).to_have_attribute("data-theme", "dark")
        expect(bar).to_have_attribute("content", "#111113")
        self.choice("外观模式", "跟随系统").check()
        expect(self.root).to_have_attribute("data-theme", "light")
        self.assertIsNone(page.evaluate("localStorage.getItem('lifeos:theme')"))

    def test_the_accent_is_chosen_in_settings_and_kept(self):
        page = self.page
        self.go("/settings")
        swatches = page.get_by_role("radiogroup", name="主题色")
        self.assertEqual(swatches.get_by_role("radio").evaluate_all("inputs => inputs.map((input) => input.value)"), ACCENTS)
        expect(self.choice("主题色", "墨绿")).to_be_checked()
        filled = page.get_by_role("switch").first
        expect(filled).to_have_css("background-color", "rgb(29, 107, 79)")
        self.choice("主题色", "靛蓝").check()
        expect(self.root).to_have_attribute("data-accent", "blue")
        expect(filled).to_have_css("background-color", "rgb(50, 98, 140)")
        page.reload()
        expect(self.choice("主题色", "靛蓝")).to_be_checked()
        expect(filled).to_have_css("background-color", "rgb(50, 98, 140)")
        # The dark appearance keeps the choice with that accent's deeper fill.
        page.emulate_media(color_scheme="dark")
        expect(filled).to_have_css("background-color", "rgb(60, 111, 155)")
        self.choice("主题色", "墨绿").check()
        expect(filled).to_have_css("background-color", "rgb(31, 122, 88)")
        self.assertIsNone(page.evaluate("localStorage.getItem('lifeos:accent')"))

    def test_a_dark_system_paints_a_dark_canvas_before_the_app_runs(self):
        page = self.open_page("/", color_scheme="dark", java_script_enabled=False)
        expect(page.locator("html")).to_have_css("background-color", DARK_CANVAS)

    def test_text_stays_readable_in_every_accent_on_every_surface(self):
        page = self.page
        self.go("/")
        text = ("--foreground", "--muted-foreground", "--faint-foreground", "--primary-ink", "--positive", "--destructive")
        surfaces = (["--card"], ["--background"], ["--muted"], ["--popover"], ["--chrome"], ["--accent", "--card"])
        pairs = [
            *([token, *surface[::-1]] for token in text for surface in surfaces),
            ["--primary-ink", "--card", "--primary-soft"],
            ["--destructive", "--card", "--destructive-soft"],
            ["--inverse-foreground", "--background", "--inverse"],
            ["--primary-foreground", "--primary"],
            ["--inverse-foreground", "--destructive-fill"],
        ]
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme)
            expect(self.root).to_have_attribute("data-theme", scheme)
            fills = set()
            for accent in ACCENTS:
                page.evaluate("(accent) => { document.documentElement.dataset.accent = accent }", accent)
                for pair, ratio in page.evaluate(CONTRAST, pairs).items():
                    with self.subTest(scheme=scheme, accent=accent, pair=pair):
                        self.assertGreaterEqual(ratio, 4.5)
                fills.add(page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--primary')"))
            # A preset missing from the stylesheet would fall back to green.
            self.assertEqual(len(fills), len(ACCENTS))


if __name__ == "__main__":
    unittest.main()
