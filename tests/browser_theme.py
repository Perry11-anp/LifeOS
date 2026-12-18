from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)
DARK_CANVAS = "rgb(25, 25, 25)"
LIGHT_CANVAS = "rgb(255, 255, 255)"
TAG_COLORS = ("gray", "brown", "orange", "yellow", "green", "blue", "purple", "pink", "red")
# Resolves each token to sRGB on a throwaway element and returns the WCAG contrast of every pair. A translucent
# layer, such as the hover fill, is composited over the surface first, as the browser paints it.
CONTRAST = """pairs => {
    const probe = document.body.appendChild(document.createElement('i'))
    const channels = (token) => {
        probe.style.color = `var(${token})`
        const [r, g, b, a = 1] = getComputedStyle(probe).color.match(/[\\d.]+/g).map(Number)
        return [r, g, b, a]
    }
    const over = ([r, g, b, a], back) => [r, g, b].map((value, index) => value * a + back[index] * (1 - a))
    const luminance = (rgb) => {
        const [r, g, b] = rgb.map((value) => {
            const c = value / 255
            return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
        })
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    }
    const result = {}
    for (const [text, surface, layer] of pairs) {
        let back = channels(surface).slice(0, 3)
        if (layer) back = over(channels(layer), back)
        const [a, b] = [luminance(over(channels(text), back)), luminance(back)]
        result[`${text} on ${surface}${layer ? ` + ${layer}` : ''}`] = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
    }
    probe.remove()
    return result
}"""


class ThemeBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        self.browser = self.enterContext(isolated_browser())

    def open_page(self, **context_options):
        page, external = local_page(self.browser, self.origin, **context_options)
        self.addCleanup(self.assertEqual, external, [])
        return page

    def test_appearance_follows_the_system_until_a_choice_is_saved(self):
        page = self.open_page(color_scheme="dark")
        root = page.locator("html")
        page.goto(self.origin)
        expect(root).to_have_attribute("data-theme", "dark")
        expect(root).to_have_css("background-color", DARK_CANVAS)
        expect(root).to_have_css("color-scheme", "dark")
        page.emulate_media(color_scheme="light")
        expect(root).to_have_attribute("data-theme", "light")
        expect(root).to_have_css("background-color", LIGHT_CANVAS)

        page.emulate_media(color_scheme="dark")
        page.goto(f"{self.origin}/#/settings")
        control = page.get_by_role("radiogroup", name="外观模式")
        expect(control.get_by_role("radio", name="跟随系统", exact=True)).to_be_checked()
        control.get_by_role("radio", name="浅色", exact=True).check()
        expect(root).to_have_attribute("data-theme", "light")
        page.reload()
        expect(root).to_have_attribute("data-theme", "light")
        expect(control.get_by_role("radio", name="浅色", exact=True)).to_be_checked()

        page.emulate_media(color_scheme="light")
        control.get_by_role("radio", name="深色", exact=True).check()
        expect(root).to_have_attribute("data-theme", "dark")
        expect(page.locator('meta[name="theme-color"]').first).to_have_attribute("content", "#191919")

        control.get_by_role("radio", name="跟随系统", exact=True).check()
        expect(root).to_have_attribute("data-theme", "light")
        self.assertIsNone(page.evaluate("localStorage.getItem('lifeos:theme')"))

    def test_dark_system_paints_a_dark_canvas_before_the_app_runs(self):
        page = self.open_page(color_scheme="dark", java_script_enabled=False)
        page.goto(self.origin)
        expect(page.locator("html")).to_have_css("background-color", DARK_CANVAS)

    def assert_text_readable(self, page):
        surfaces = ("--surface", "--canvas", "--surface-subtle")
        layers = (None, "--surface-hover", "--surface-selected", "--accent-soft")
        text = [
            # Both text levels and links stay readable on every surface, hovered and selected included.
            *((token, surface, layer) for token in ("--ink", "--muted", "--accent-ink") for surface in surfaces for layer in layers),
            *((token, surface) for token in ("--error", "--trend-up", "--trend-down") for surface in surfaces),
            ("--on-accent", "--accent"), ("--on-accent", "--accent-hover"),
            ("--on-danger", "--error-fill"), ("--on-danger", "--error-fill-hover"),
            ("--on-ink", "--ink"), ("--tooltip-ink", "--tooltip-surface"),
            # Tags carry their own text; callouts put body and muted text on the same surfaces.
            *((token, f"--tag-{color}-surface") for color in TAG_COLORS for token in (f"--tag-{color}-ink", "--ink", "--muted")),
        ]
        # Field edges and the focus ring need 3:1 against whatever they sit on.
        edges = [(token, surface) for token in ("--control-border", "--focus") for surface in surfaces]
        for pairs, minimum in ((text, 4.5), (edges, 3)):
            for pair, ratio in page.evaluate(CONTRAST, pairs).items():
                with self.subTest(pair=pair):
                    self.assertGreaterEqual(ratio, minimum)

    def test_light_text_stays_readable(self):
        page = self.open_page(color_scheme="light")
        page.goto(self.origin)
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        self.assert_text_readable(page)

    def test_dark_text_and_filled_controls_stay_readable(self):
        page = self.open_page(color_scheme="dark")
        page.goto(self.origin)
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        self.assert_text_readable(page)

        # White labels sit on the deeper fills: the main button and the delete confirmation.
        filled = page.evaluate("""() => {
            const probe = document.body.appendChild(document.createElement('i'))
            const read = (token) => { probe.style.color = `var(${token})`; return getComputedStyle(probe).color }
            const colors = { accent: read('--accent'), error: read('--error-fill'), errorHover: read('--error-fill-hover') }
            probe.remove()
            return colors
        }""")
        self.assertEqual(filled, {"accent": "rgb(29, 106, 200)", "error": "rgb(196, 55, 44)", "errorHover": "rgb(209, 69, 59)"})
        add = page.get_by_role("button", name="添加事项")
        page.get_by_role("textbox", name="事项名称").fill("检查深色按钮")
        expect(add).to_have_css("color", "rgb(255, 255, 255)")
        expect(add).to_have_css("background-color", "rgb(29, 106, 200)")


if __name__ == "__main__":
    unittest.main()
