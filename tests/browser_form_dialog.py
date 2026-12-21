from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


class FormDialogBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        self.browser = self.enterContext(isolated_browser())

    def open_dreams(self, **context_options):
        page, external = local_page(self.browser, self.origin, reduced_motion="reduce", **context_options)
        self.addCleanup(self.assertEqual, external, [])
        page.goto(f"{self.origin}/#/dreams")
        expect(page.get_by_role("heading", name="理想看板")).to_be_visible()
        return page

    @staticmethod
    def settled(dialog):
        # Reduced motion shortens the entrance to 0.01ms but does not skip it: measure after it ends.
        dialog.evaluate("(element) => Promise.all(element.getAnimations().map((animation) => animation.finished))")
        return dialog

    def test_desktop_dialog_creates_and_edits_a_dream_without_losing_typed_text(self):
        page = self.open_dreams(viewport={"width": 1440, "height": 900})
        add = page.get_by_role("button", name="新建理想")
        add.click()
        dialog = page.get_by_role("dialog", name="新建理想")
        name = dialog.get_by_label("理想名称")
        expect(name).to_be_focused()
        box = self.settled(dialog).bounding_box()
        self.assertAlmostEqual(box["x"] + box["width"] / 2, 720, delta=1)
        self.assertAlmostEqual(box["y"] + box["height"] / 2, 450, delta=1)

        # Nothing typed: Escape closes at once and focus goes back to the add button.
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(add).to_be_focused()

        add.click()
        name.fill("财富自由")
        page.keyboard.press("Escape")
        keep_editing = dialog.get_by_role("button", name="继续编辑")
        expect(dialog.get_by_text("放弃未保存的内容？")).to_be_visible()
        expect(keep_editing).to_be_focused()
        keep_editing.click()
        expect(dialog.get_by_text("放弃未保存的内容？")).to_have_count(0)
        expect(name).to_have_value("财富自由")
        expect(name).to_be_focused()

        # A click on the backdrop asks the same question; 放弃 then closes the form.
        page.mouse.click(400, 450)
        expect(dialog.get_by_text("放弃未保存的内容？")).to_be_visible()
        dialog.get_by_role("button", name="放弃").click()
        expect(dialog).to_have_count(0)
        add.click()
        expect(name).to_have_value("")

        name.fill("财富自由")
        dialog.get_by_label("目标日期").fill("2036-06-20")
        name.press("Enter")
        expect(dialog).to_have_count(0)
        board = page.get_by_role("group", name="理想看板")
        expect(board.get_by_role("link", name="财富自由")).to_have_attribute("aria-current", "true")
        detail = page.get_by_role("region", name="理想详情")
        expect(detail.get_by_role("heading", name="财富自由")).to_be_visible()

        edit = detail.get_by_role("button", name="编辑理想")
        edit.click()
        dialog = page.get_by_role("dialog", name="编辑理想")
        expect(dialog.get_by_label("理想名称")).to_have_value("财富自由")
        expect(dialog.get_by_label("目标日期")).to_have_value("2036-06-20")
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(edit).to_be_focused()

        edit.click()
        dialog.get_by_label("为什么重要").fill("想把时间花在自己选择的事上")
        dialog.get_by_label("为什么重要").press("Control+Enter")
        expect(dialog).to_have_count(0)
        expect(detail.get_by_text("想把时间花在自己选择的事上")).to_be_visible()

    def test_failed_save_keeps_the_dialog_open_with_the_error(self):
        page = self.open_dreams(viewport={"width": 1440, "height": 900})
        page.route("**/api/dreams", lambda route: route.fulfill(status=500, json={"error": "资料库暂时无法写入。"}))
        page.get_by_role("button", name="新建理想").click()
        dialog = page.get_by_role("dialog", name="新建理想")
        dialog.get_by_label("理想名称").fill("去50个不同国家旅游")
        dialog.get_by_role("button", name="保存理想").click()
        expect(dialog.get_by_role("alert")).to_have_text("资料库暂时无法写入。")
        expect(dialog.get_by_label("理想名称")).to_have_value("去50个不同国家旅游")

        page.unroute("**/api/dreams")
        dialog.get_by_role("button", name="保存理想").click()
        expect(dialog).to_have_count(0)
        expect(page.get_by_role("region", name="理想详情").get_by_role("heading", name="去50个不同国家旅游")).to_be_visible()

    def test_going_back_to_another_dream_closes_the_edit_form_without_saving(self):
        page = self.open_dreams(viewport={"width": 1440, "height": 900})
        for title in ("财富自由", "去50个不同国家旅游"):
            response = page.request.post(f"{self.origin}/api/dreams", data={"title": title})
            self.assertTrue(response.ok, response.text())
        page.reload()
        board = page.get_by_role("group", name="理想看板")
        detail = page.get_by_role("region", name="理想详情")
        board.get_by_role("link", name="去50个不同国家旅游").click()
        expect(detail.get_by_role("heading", name="去50个不同国家旅游")).to_be_visible()
        detail.get_by_role("button", name="编辑理想").click()
        dialog = page.get_by_role("dialog", name="编辑理想")
        dialog.get_by_label("理想名称").fill("去60个不同国家旅游")

        # The Android back button moves through the same history.
        page.go_back()
        expect(dialog).to_have_count(0)
        expect(detail.get_by_role("heading", name="财富自由")).to_be_visible()
        page.reload()
        expect(board.get_by_role("link", name="财富自由")).to_be_visible()
        expect(board.get_by_role("link", name="去50个不同国家旅游")).to_be_visible()
        expect(board.get_by_role("link", name="去60个不同国家旅游")).to_have_count(0)

    def test_phone_sheet_rises_from_the_bottom_with_its_actions_on_top(self):
        page = self.open_dreams(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page.get_by_role("button", name="新建理想").click()
        dialog = page.get_by_role("dialog", name="新建理想")
        save = dialog.get_by_role("button", name="保存理想")
        expect(save).to_have_text("保存", use_inner_text=True)
        layout = self.settled(dialog).evaluate("""(dialog) => {
            const box = (element) => element.getBoundingClientRect().toJSON()
            const button = (label) => [...dialog.querySelectorAll('button')].find((item) => item.innerText.trim() === label)
            return {
                sheet: box(dialog),
                title: box(dialog.querySelector('h2')),
                cancel: box(button('取消')),
                save: box(button('保存')),
                field: box(dialog.querySelector('input')),
                viewport: { width: innerWidth, height: innerHeight },
            }
        }""")
        self.assertAlmostEqual(layout["sheet"]["bottom"], layout["viewport"]["height"], delta=1)
        self.assertAlmostEqual(layout["sheet"]["width"], layout["viewport"]["width"], delta=1)
        self.assertLess(layout["cancel"]["right"], layout["title"]["left"])
        self.assertGreater(layout["save"]["left"], layout["title"]["right"])
        self.assertLess(layout["save"]["bottom"], layout["field"]["top"])
        self.assertGreaterEqual(layout["save"]["height"], 44)
        self.assertGreaterEqual(layout["cancel"]["height"], 44)

        dialog.get_by_label("理想名称").fill("学会弹钢琴")
        save.click()
        expect(dialog).to_have_count(0)
        expect(page.get_by_role("group", name="理想看板").get_by_role("link", name="学会弹钢琴")).to_have_attribute(
            "aria-current", "true",
        )


if __name__ == "__main__":
    unittest.main()
