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

    def open(self, path, heading, **context_options):
        page, external = local_page(self.browser, self.origin, reduced_motion="reduce", **context_options)
        self.addCleanup(self.assertEqual, external, [])
        page.goto(f"{self.origin}/#/{path}")
        expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
        return page

    def open_dreams(self, **context_options):
        return self.open("dreams", "理想看板", **context_options)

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

    def test_every_page_opens_its_new_record_form_in_the_dialog(self):
        page = self.open("moments", "成长时间线", viewport={"width": 1440, "height": 900})
        for path, heading, label, first_field in (
            ("moments", "成长时间线", "记录重要时刻", "时刻名称"),
            ("hobbies", "爱好档案", "新建爱好", "爱好名称"),
            ("learning", "学习方向", "新建学习方向", "方向名称"),
            ("health", "活动安排", "安排运动", "安排的运动项目"),
            ("health", "健康记录", "记录健康数据", "记录类型"),
            ("career", "项目看板", "新建项目", "项目名称"),
            ("career", "人脉管理", "新建联系人", "联系人姓名"),
            ("annual-plan", "2026 年目标", "新建年度目标", "年度目标名称"),
            ("practice", "技能", "新增技能", "技能名称"),
        ):
            with self.subTest(label):
                page.goto(f"{self.origin}/#/{path}")
                expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
                add = page.get_by_role("button", name=label, exact=True)
                add.click()
                dialog = page.get_by_role("dialog", name=label)
                # Not exact: the text of a label that wraps a select includes its options.
                expect(dialog.get_by_label(first_field)).to_be_focused()
                # Annual plan forms are components that leave the page on close; focus still comes back.
                page.keyboard.press("Escape")
                expect(dialog).to_have_count(0)
                expect(add).to_be_focused()

    def test_required_fields_stop_ctrl_enter_and_a_failed_save_stays_in_the_dialog(self):
        page = self.open("hobbies", "爱好档案", viewport={"width": 1440, "height": 900})
        page.get_by_role("button", name="新建爱好", exact=True).click()
        dialog = page.get_by_role("dialog", name="新建爱好")
        name = dialog.get_by_label("爱好名称", exact=True)
        description = dialog.get_by_label("爱好说明", exact=True)
        description.fill("周末画水彩")
        description.press("Control+Enter")
        expect(name).to_be_focused()
        self.assertTrue(name.evaluate("(field) => field.validity.valueMissing"))

        page.route("**/api/hobbies", lambda route: (
            route.fulfill(status=500, json={"error": "资料库暂时无法写入。"}) if route.request.method == "POST" else route.continue_()
        ))
        name.fill("绘画")
        description.press("Control+Enter")
        expect(dialog.get_by_role("alert")).to_have_text("资料库暂时无法写入。")
        expect(page.get_by_role("alert")).to_have_count(1)

        page.unroute("**/api/hobbies")
        dialog.get_by_role("button", name="保存爱好").click()
        expect(dialog).to_have_count(0)
        expect(page.get_by_role("link", name="绘画", exact=True)).to_have_attribute("aria-current", "true")
        expect(page.get_by_text("周末画水彩", exact=True)).to_be_visible()


    def test_finishing_a_practice_or_exercise_opens_a_dialog_over_its_row(self):
        page = self.open("practice", "技能", viewport={"width": 1440, "height": 900})

        def post(resource, **fields):
            response = page.request.post(f"{self.origin}/api/{resource}", data=fields)
            self.assertTrue(response.ok, response.text())
            return response.json()

        skill = post("skills", name="指弹")
        for title in ("练习音阶", "练习琶音"):
            post("actions", kind="practice", title=title, date=str(TODAY), skillId=skill["id"])
        post("health-schedules", name="晨跑", startsOn=str(TODAY), intervalDays=1)

        page.goto(f"{self.origin}/#/practice?skill={skill['id']}")
        page.reload()
        finish = page.locator(".hover-row", has_text="练习音阶").get_by_role("button", name="完成练习", exact=True)
        finish.click()
        dialog = page.get_by_role("dialog", name="完成练习")
        expect(dialog.get_by_text("练习音阶", exact=True)).to_be_visible()
        # The date already holds the usual value, so the dialog starts in the minutes field.
        expect(dialog.get_by_label("实际时长（分钟）", exact=True)).to_be_focused()
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(finish).to_be_focused()
        finish.click()
        dialog.get_by_label("实际时长（分钟）", exact=True).fill("20")
        dialog.get_by_role("button", name="保存练习").click()
        expect(dialog).to_have_count(0)
        expect(page.get_by_text("1 次练习 · 累计 20 分钟", exact=True)).to_be_visible()

        # On the home page the row stays in place behind the dialog, and closing it goes back to the checkbox.
        page.goto(f"{self.origin}/#/")
        checkbox = page.get_by_role("checkbox", name="为「练习琶音」标记完成")
        checkbox.click()
        expect(dialog.get_by_text("练习琶音", exact=True)).to_be_visible()
        expect(page.locator(".action-row", has_text="练习琶音").locator(".action-checkbox")).to_be_visible()
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(checkbox).to_be_focused()

        run = page.get_by_role("button", name="完成运动", exact=True)
        run.click()
        exercise = page.get_by_role("dialog", name="完成运动")
        expect(exercise.get_by_text("晨跑", exact=True)).to_be_visible()
        expect(exercise.get_by_label("实际时长（分钟）", exact=True)).to_be_focused()
        page.keyboard.press("Escape")
        expect(exercise).to_have_count(0)
        expect(run).to_be_focused()

if __name__ == "__main__":
    unittest.main()
