from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)
DARK_CANVAS = "rgb(17, 17, 19)"
LIGHT_CANVAS = "rgb(242, 242, 244)"
ACCENTS = ("green", "teal", "blue", "purple", "amber", "graphite")
# Resolves a token to the colour the page paints with it.
READ = """token => {
    const probe = document.body.appendChild(document.createElement('i'))
    probe.style.color = `var(${token})`
    const color = getComputedStyle(probe).color
    probe.remove()
    return color
}"""
# Resolves each token to sRGB on a throwaway element and returns the WCAG contrast of every pair.
CONTRAST = """pairs => {
    const probe = document.body.appendChild(document.createElement('i'))
    const channels = (token) => {
        probe.style.color = `var(${token})`
        return getComputedStyle(probe).color.match(/[\\d.]+/g).slice(0, 3).map(Number)
    }
    const luminance = (rgb) => {
        const [r, g, b] = rgb.map((value) => {
            const c = value / 255
            return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
        })
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    }
    const result = {}
    for (const [text, surface] of pairs) {
        const [a, b] = [luminance(channels(text)), luminance(channels(surface))]
        result[`${text} on ${surface}`] = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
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
        expect(page.locator('meta[name="theme-color"]').first).to_have_attribute("content", "#f2f2f4")
        page.reload()
        expect(root).to_have_attribute("data-theme", "light")
        expect(control.get_by_role("radio", name="浅色", exact=True)).to_be_checked()

        page.emulate_media(color_scheme="light")
        control.get_by_role("radio", name="深色", exact=True).check()
        expect(root).to_have_attribute("data-theme", "dark")
        expect(page.locator('meta[name="theme-color"]').first).to_have_attribute("content", "#111113")

        control.get_by_role("radio", name="跟随系统", exact=True).check()
        expect(root).to_have_attribute("data-theme", "light")
        self.assertIsNone(page.evaluate("localStorage.getItem('lifeos:theme')"))

    def test_accent_is_chosen_in_settings_and_kept(self):
        page = self.open_page(color_scheme="light")
        root = page.locator("html")
        page.goto(f"{self.origin}/#/settings")
        swatches = page.get_by_role("radiogroup", name="主题色")
        self.assertEqual(swatches.get_by_role("radio").evaluate_all("inputs => inputs.map((input) => input.value)"), list(ACCENTS))
        expect(swatches.get_by_role("radio", name="墨绿", exact=True)).to_be_checked()
        expect(root).to_have_attribute("data-accent", "green")
        save = page.get_by_role("button", name="保存首页摘要设置")
        expect(save).to_have_css("background-color", "rgb(29, 107, 79)")

        swatches.get_by_role("radio", name="靛蓝", exact=True).check()
        expect(root).to_have_attribute("data-accent", "blue")
        expect(save).to_have_css("background-color", "rgb(50, 98, 140)")
        expect(page.get_by_text("主题色靛蓝", exact=True)).to_be_visible()
        self.assertEqual(page.evaluate("localStorage.getItem('lifeos:accent')"), "blue")
        page.reload()
        expect(swatches.get_by_role("radio", name="靛蓝", exact=True)).to_be_checked()
        expect(save).to_have_css("background-color", "rgb(50, 98, 140)")
        # The dark appearance keeps the choice with that accent's deeper fill.
        page.emulate_media(color_scheme="dark")
        expect(save).to_have_css("background-color", "rgb(60, 111, 155)")

        swatches.get_by_role("radio", name="墨绿", exact=True).check()
        expect(root).to_have_attribute("data-accent", "green")
        expect(save).to_have_css("background-color", "rgb(31, 122, 88)")
        self.assertIsNone(page.evaluate("localStorage.getItem('lifeos:accent')"))

    def test_dark_system_paints_a_dark_canvas_before_the_app_runs(self):
        page = self.open_page(color_scheme="dark", java_script_enabled=False)
        page.goto(self.origin)
        expect(page.locator("html")).to_have_css("background-color", DARK_CANVAS)

    def assert_text_readable(self, page):
        # Every accent keeps its text readable on each surface and its labels readable on its fill.
        text = ("--ink", "--muted", "--faint", "--accent-ink", "--positive", "--error")
        fills = set()
        for accent in ACCENTS:
            page.evaluate("accent => { document.documentElement.dataset.accent = accent }", accent)
            contrast = page.evaluate(CONTRAST, [
                *((token, surface) for token in text for surface in ("--surface", "--canvas", "--surface-subtle")),
                ("--on-ink", "--ink"),
                ("--on-accent", "--accent"),
            ])
            for pair, ratio in contrast.items():
                with self.subTest(accent=accent, pair=pair):
                    self.assertGreaterEqual(ratio, 4.5)
            fills.add(page.evaluate(READ, "--accent"))
        # A preset missing from the stylesheet would fall back to green.
        self.assertEqual(len(fills), len(ACCENTS))
        page.evaluate("() => { document.documentElement.dataset.accent = 'green' }")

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
        filled = {name: page.evaluate(READ, token) for name, token in (
            ("accent", "--accent"), ("error", "--error-fill"), ("errorHover", "--error-fill-hover"),
        )}
        self.assertEqual(filled, {"accent": "rgb(31, 122, 88)", "error": "rgb(196, 55, 44)", "errorHover": "rgb(209, 69, 59)"})
        add = page.get_by_role("button", name="添加事项")
        page.get_by_role("textbox", name="事项名称").fill("检查深色按钮")
        expect(add).to_have_css("color", "rgb(255, 255, 255)")
        expect(add).to_have_css("background-color", "rgb(31, 122, 88)")


if __name__ == "__main__":
    unittest.main()
