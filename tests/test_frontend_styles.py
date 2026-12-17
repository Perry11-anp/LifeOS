"""Static checks for the style rules in DESIGN.md that a screenshot cannot catch."""

from pathlib import Path
import re
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "frontend" / "src"
# Colors live in the design tokens; the browser chrome color in theme.ts cannot read a CSS variable.
COLOR_SOURCES = {SOURCE / "design" / "tokens.css", SOURCE / "theme.ts"}
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color-mix)\(")
STYLE_BLOCK = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S)


def stylesheets():
    for path in sorted(SOURCE.rglob("*.css")):
        yield path, path.read_text(encoding="utf-8")
    for path in sorted(SOURCE.rglob("*.vue")):
        for block in STYLE_BLOCK.findall(path.read_text(encoding="utf-8")):
            yield path, block


def preludes(css):
    """Yield every selector or at-rule prelude with the at-rule preludes around it."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    stack, start = [], 0
    for index, char in enumerate(css):
        if char == "{":
            prelude = " ".join(css[start:index].split())
            yield prelude, tuple(stack)
            stack.append(prelude)
        elif char == "}" and stack:
            stack.pop()
        if char in "{};":
            start = index + 1


class FrontendStyleTests(unittest.TestCase):
    def test_hover_styles_apply_only_to_pointers_that_hover(self):
        # On touch screens :hover sticks after a tap, so every hover rule sits inside @media (hover: hover).
        loose = [
            f"{path.relative_to(SOURCE)}: {prelude}"
            for path, css in stylesheets()
            for prelude, around in preludes(css)
            if ":hover" in prelude and not prelude.startswith("@")
            and not any("(hover: hover)" in rule for rule in around)
        ]
        self.assertEqual(loose, [])

    def test_colors_come_from_design_tokens(self):
        literal = [
            f"{path.relative_to(SOURCE)}: {match}"
            for path in sorted(SOURCE.rglob("*"))
            if path.suffix in {".css", ".ts", ".vue"} and path not in COLOR_SOURCES
            for match in COLOR.findall(path.read_text(encoding="utf-8"))
        ]
        self.assertEqual(literal, [])

    def test_the_checks_see_what_they_look_for(self):
        found = list(preludes("@media (hover: hover) { .a:hover { color: red; } } .b:hover { x: y; }"))
        self.assertIn((".a:hover", ("@media (hover: hover)",)), found)
        self.assertIn((".b:hover", ()), found)
        self.assertTrue(COLOR.search("border: 1px solid #fff;"))
        self.assertTrue(COLOR.search("background: rgb(0 0 0 / 10%);"))
        self.assertFalse(COLOR.search('<template #account="{ user }">'))


if __name__ == "__main__":
    unittest.main()
