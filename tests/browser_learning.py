import re
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import add_record, isolated_browser, local_page, serving


STATIC = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


class LearningBrowserTest(unittest.TestCase):
    """终身学习是页面化板块：学习方向和学习资料是两个数据库，资料的每日行动在资料页里安排。"""

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        self.page, external = local_page(browser, self.origin, viewport={"width": 1280, "height": 900})
        errors = []
        self.page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(external + errors, []))

    def post(self, resource, **data):
        response = self.page.request.post(f"{self.origin}/api/{resource}", data=data)
        self.assertTrue(response.ok, response.text())
        return response.json()["id"]

    def progress(self, scope, label, completed, total):
        bar = scope.get_by_role("progressbar", name=label, exact=True)
        expect(bar).to_have_attribute("max", str(max(total, 1)))
        expect(bar).to_have_attribute("value", str(completed))

    def test_resource_notes_status_and_actions_count_toward_its_direction(self):
        page = self.page
        page.goto(self.origin)
        page.get_by_role("navigation").get_by_role("link", name="终身学习").click()
        direction = add_record(page, "学习方向", "学习方向", "色彩研究")
        direction.get_by_role("link", name="添加资料").click()
        title = page.get_by_role("textbox", name="学习资料名称")
        title.fill("色彩笔记")
        title.press("Enter")
        expect(page).to_have_url(re.compile(r"/learning/learning-resources/1\?direction=1$"))
        expect(page.get_by_label("学习方向", exact=True).locator("option:checked")).to_have_text("色彩研究")
        page.get_by_label("学习状态").select_option(label="在学")
        page.get_by_label("学习笔记").fill("留意冷暖变化")
        page.get_by_label("学习笔记").blur()

        page.get_by_role("textbox", name="行动名称").fill("对比两种颜色")
        page.get_by_role("button", name="安排行动").click()
        self.progress(page, "色彩笔记的行动进度", 0, 1)
        page.get_by_role("checkbox", name="为「对比两种颜色」标记完成").click()
        self.progress(page, "色彩笔记的行动进度", 1, 1)

        page.get_by_role("link", name="打开色彩研究").click()
        expect(page.get_by_role("heading", name="色彩研究", level=1)).to_be_visible()
        self.progress(page, "色彩研究的学习进度", 0, 1)
        page.get_by_role("link", name="色彩笔记", exact=True).click()
        page.get_by_label("学习状态").select_option(label="已学完")
        expect(page.get_by_label("学习笔记")).to_have_value("留意冷暖变化")
        page.go_back()
        self.progress(page, "色彩研究的学习进度", 1, 1)

        page.goto(f"{self.origin}/#/learning")
        resources = page.get_by_role("region", name="学习资料")
        expect(resources.get_by_role("heading", name="已学完 1 个学习资料")).to_be_visible()
        page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
        action = page.get_by_role("listitem").filter(has_text="对比两种颜色")
        expect(action.get_by_text("终身学习", exact=True)).to_be_visible()
        action.get_by_role("link", name="查看来源").click()
        expect(page.get_by_role("heading", name="色彩笔记", level=1)).to_be_visible()

    def test_resource_moves_to_another_direction_from_its_page(self):
        page = self.page
        original = self.post("learning-directions", name="色彩学")
        self.post("learning-directions", name="视觉设计")
        resource = self.post("learning-resources", directionId=original, name="色彩辞典", kind="book", status="active")
        page.goto(f"{self.origin}/#/learning/learning-resources/{resource}")
        page.get_by_label("学习方向", exact=True).select_option(label="视觉设计")
        page.get_by_role("link", name="打开视觉设计").click()
        expect(page.get_by_role("link", name="色彩辞典", exact=True)).to_be_visible()
        page.reload()
        self.progress(page, "视觉设计的学习进度", 0, 1)

    def test_deleting_a_direction_removes_its_resources_and_keeps_actions_on_home(self):
        page = self.page
        direction = self.post("learning-directions", name="色彩学")
        first = self.post("learning-resources", directionId=direction, name="色彩辞典", kind="book", status="active")
        self.post("learning-resources", directionId=direction, name="配色课", kind="course", status="planned")
        self.post("actions", kind="learning", resourceId=first, title="读第一章", date=TODAY.isoformat())
        dialog = page.get_by_role("alertdialog")

        page.goto(f"{self.origin}/#/learning/learning-resources/{first}")
        page.get_by_role("button", name="更多操作", exact=True).click()
        page.get_by_role("menuitem", name="删除学习资料").click()
        dialog.get_by_role("button", name="删除学习资料", exact=True).click()
        expect(page).to_have_url(re.compile(r"/learning$"))
        resources = page.get_by_role("region", name="学习资料")
        expect(resources.get_by_role("link", name="色彩辞典")).to_have_count(0)

        page.goto(f"{self.origin}/#/learning/{direction}")
        page.get_by_role("button", name="更多操作", exact=True).click()
        page.get_by_role("menuitem", name="删除学习方向").click()
        expect(dialog).to_contain_text("此方向下的学习资料也会删除")
        dialog.get_by_role("button", name="删除学习方向", exact=True).click()
        expect(resources.get_by_role("link", name="配色课")).to_have_count(0)
        page.reload()
        expect(page.get_by_role("region", name="学习方向").get_by_role("link", name="色彩学")).to_have_count(0)

        page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
        action = page.get_by_role("listitem").filter(has_text="读第一章")
        expect(action.get_by_text("临时事项", exact=True)).to_be_visible()


if __name__ == "__main__":
    unittest.main()
