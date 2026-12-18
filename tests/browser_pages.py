from base64 import b64decode
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 12, 18)
PNG = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWU0AAAAASUVORK5CYII=")


class PagesBrowserTest(unittest.TestCase):
    """人生理想作为第一个页面化板块：数据库视图、侧边预览、就地编辑、正文和页面外观。"""

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        self.page, external = local_page(browser, self.origin, viewport={"width": 1280, "height": 900})
        self.addCleanup(self.assertEqual, external, [])
        self.errors = []
        self.page.on("console", lambda message: self.errors.append(message.text) if message.type == "error" else None)
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(self.errors, []))

    def post(self, resource, **data):
        response = self.page.request.post(f"{self.origin}/api/{resource}", data=data)
        self.assertTrue(response.ok, response.text())
        return response.json()

    def test_create_in_peek_edit_in_place_and_return_focus(self):
        page = self.page
        goal = self.post("annual-goals", title="完成十首原创", year=2026)
        page.goto(f"{self.origin}/#/dreams")
        expect(page.get_by_role("heading", name="人生理想", level=1)).to_be_visible()
        database = page.get_by_role("region", name="理想清单")
        expect(database.get_by_text("还没有理想。")).to_be_visible()

        database.get_by_role("button", name="新建理想").first.click()
        peek = page.get_by_role("dialog", name="新理想")
        title = peek.get_by_role("textbox", name="理想名称")
        expect(title).to_be_focused()
        expect(peek.get_by_text("输入名称后按 Enter 创建理想。")).to_be_visible()
        title.press_sequentially("用音乐表达自己")
        title.press("Enter")
        expect(page).to_have_url(re.compile(r"peek=dreams:1$"))
        peek = page.get_by_role("dialog", name="用音乐表达自己")
        expect(peek.get_by_role("textbox", name="理想名称")).to_be_focused()

        peek.get_by_label("目标日期").fill("2027-12-31")
        peek.get_by_label("为什么重要").fill("想把听到的感受写成曲子。")
        peek.get_by_label("实现标准").click()
        peek.get_by_label("实现标准").fill("还没想好")
        peek.get_by_label("实现标准").press("Escape")
        expect(peek.get_by_label("实现标准")).to_have_value("")
        expect(peek).to_be_visible()

        peek.get_by_label("已有年度目标").select_option(label="2026 年 · 完成十首原创")
        peek.get_by_role("button", name="关联已有年度目标").click()
        expect(peek.get_by_role("link", name="完成十首原创")).to_be_visible()

        body = peek.get_by_role("textbox", name="用音乐表达自己的正文")
        body.click()
        page.keyboard.type("## 第一步")
        page.keyboard.press("Enter")
        page.keyboard.type("- 每天写八小节")
        expect(body.locator("h3")).to_have_text("第一步")
        expect(page.locator(".save-status")).to_have_text("已保存")

        page.keyboard.press("Escape")
        expect(body).not_to_be_focused()
        expect(peek).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.get_by_role("dialog")).to_have_count(0)
        expect(page).not_to_have_url(re.compile("peek="))
        card = database.locator('[data-record="dreams:1"]')
        expect(card).to_be_focused()
        expect(database.get_by_role("listitem")).to_contain_text("2027年12月31日")

        saved = page.request.get(f"{self.origin}/api/planning").json()
        self.assertEqual(saved["dreams"], [{
            "id": 1, "title": "用音乐表达自己", "reason": "想把听到的感受写成曲子。", "criteria": "", "targetDate": "2027-12-31",
        }])
        self.assertEqual([item["dreamId"] for item in saved["annualChoices"] if item["id"] == goal["id"]], [1])
        body_saved = page.request.get(f"{self.origin}/api/pages/dreams:1").json()["body"]
        # The editor keeps an empty paragraph after the last block, so writing can always continue below it.
        self.assertEqual([node["type"] for node in body_saved["content"]], ["heading", "bulletList", "paragraph"])

    def test_views_sort_fields_and_search_are_remembered(self):
        page = self.page
        self.post("dreams", title="环游世界", targetDate="2030-06-01", reason="看看不同的生活。")
        self.post("dreams", title="写一本书", targetDate="2028-03-01")
        page.goto(f"{self.origin}/#/dreams")
        database = page.get_by_role("region", name="理想清单")
        expect(database.get_by_role("button", name="画廊")).to_have_attribute("aria-pressed", "true")

        database.get_by_role("button", name="表格").click()
        table = database.get_by_role("table")
        expect(table.get_by_role("columnheader")).to_have_text(["名称", "目标日期", "目标进度", "操作"])
        database.get_by_role("button", name="显示的属性").click()
        page.get_by_role("menuitemcheckbox", name="为什么重要").click()
        expect(table.get_by_role("cell", name="看看不同的生活。")).to_be_visible()
        database.get_by_role("button", name="排序").click()
        page.get_by_role("menuitemradio", name="目标日期：从早到晚").click()
        expect(table.get_by_role("rowheader")).to_have_text(["写一本书", "环游世界"])

        page.reload()
        table = database.get_by_role("table")
        expect(database.get_by_role("button", name="表格")).to_have_attribute("aria-pressed", "true")
        expect(table.get_by_role("rowheader")).to_have_text(["写一本书", "环游世界"])
        expect(table.get_by_role("columnheader", name="为什么重要")).to_be_visible()
        database.get_by_role("button", name="排序").click()
        expect(page.get_by_role("menuitemradio", name="目标日期：从早到晚")).to_have_attribute("aria-checked", "true")
        page.keyboard.press("Escape")

        database.get_by_role("button", name="搜索理想清单").click()
        search = database.get_by_role("searchbox", name="搜索理想清单")
        expect(search).to_be_focused()
        search.fill("书")
        expect(table.get_by_role("rowheader")).to_have_text(["写一本书"])
        expect(page.get_by_role("status").filter(has_text="找到 1 个理想。")).to_have_count(1)
        search.fill("钢琴")
        expect(database.get_by_text("没有找到包含「钢琴」的理想。")).to_be_visible()
        search.press("Escape")
        expect(table.get_by_role("rowheader")).to_have_count(2)
        page.keyboard.press("Escape")
        expect(database.get_by_role("button", name="搜索理想清单")).to_be_focused()

        database.get_by_role("button", name="看板").click()
        waiting = database.get_by_role("heading", name=re.compile("^待关联年度目标"))
        expect(waiting).to_contain_text("2")

        row = database.get_by_role("button", name="「写一本书」的更多操作")
        database.get_by_role("button", name="列表").click()
        database.get_by_role("listitem").filter(has_text="写一本书").hover()
        row.click()
        page.get_by_role("menuitem", name="删除理想").click()
        dialog = page.get_by_role("alertdialog", name="删除「写一本书」？")
        expect(dialog).to_contain_text("页面正文和图片会一起删除")
        dialog.get_by_role("button", name="删除理想").click()
        expect(page.get_by_role("status").filter(has_text="已删除「写一本书」。")).to_have_count(1)
        expect(database.get_by_role("listitem")).to_have_count(1)
        expect(database.locator('[data-record="dreams:1"]')).to_be_focused()

    def test_record_page_icon_cover_title_and_delete(self):
        page = self.page
        dream = self.post("dreams", title="组建乐队")
        page.goto(f"{self.origin}/#/dreams/{dream['id']}")
        breadcrumb = page.get_by_role("navigation", name="当前位置")
        expect(breadcrumb.get_by_role("link", name="人生理想")).to_be_visible()
        expect(breadcrumb.get_by_role("listitem").last).to_have_text("组建乐队")
        expect(page).to_have_title("组建乐队 · LifeOS")

        page.get_by_role("button", name="添加图标").click()
        page.get_by_role("dialog", name="添加图标").get_by_role("button", name="🎸").click()
        expect(page.get_by_role("button", name="更换图标")).to_have_text("🎸")
        expect(breadcrumb.get_by_role("listitem").last).to_have_text("🎸 组建乐队")
        with page.expect_file_chooser() as chooser:
            page.get_by_role("button", name="添加封面").click()
        chooser.value.set_files({"name": "封面.png", "mimeType": "image/png", "buffer": PNG})
        cover = page.locator(".page-cover img")
        expect(cover).to_have_attribute("src", re.compile(r"^/api/attachments/\d+$"))
        page.get_by_role("button", name="移除封面").click()
        expect(cover).to_have_count(0)

        title = page.get_by_role("textbox", name="理想名称")
        title.fill("组建一支乐队")
        title.press("Enter")
        expect(breadcrumb.get_by_role("listitem").last).to_have_text("🎸 组建一支乐队")
        expect(page).to_have_title("组建一支乐队 · LifeOS")
        title.fill("")
        title.press("Tab")
        expect(title).to_have_value("组建一支乐队")

        page.get_by_role("link", name="人生理想").first.click()
        database = page.get_by_role("region", name="理想清单")
        expect(database.locator('[data-record="dreams:1"]')).to_contain_text("🎸")

        page.goto(f"{self.origin}/#/dreams/{dream['id']}")
        page.get_by_role("button", name="更多操作").click()
        page.get_by_role("menuitem", name="删除理想").click()
        page.get_by_role("alertdialog").get_by_role("button", name="删除理想").click()
        expect(page).to_have_url(re.compile(r"#/dreams$"))
        expect(database.get_by_text("还没有理想。")).to_be_visible()
        self.assertEqual(page.request.get(f"{self.origin}/api/pages/dreams:1").status, 404)

        page.goto(f"{self.origin}/#/dreams/9")
        expect(page.get_by_role("heading", name="找不到这个理想")).to_be_visible()

    def test_slash_menu_inserts_blocks(self):
        page = self.page
        self.post("dreams", title="学会作曲")
        page.goto(f"{self.origin}/#/dreams/1")
        body = page.get_by_role("textbox", name="学会作曲的正文")
        body.click()
        page.keyboard.type("/待办")
        menu = page.get_by_role("listbox", name="插入内容")
        expect(menu.get_by_role("option")).to_have_count(1)
        expect(menu.get_by_role("option", name=re.compile("^待办清单"))).to_have_attribute("aria-selected", "true")
        page.keyboard.press("Enter")
        expect(menu).to_be_hidden()
        page.keyboard.type("买一把吉他")
        expect(body.get_by_role("checkbox", name="未完成：买一把吉他")).to_be_visible()
        page.keyboard.press("Enter")
        page.keyboard.press("Enter")
        page.keyboard.type("/")
        expect(menu).to_be_visible()
        page.keyboard.press("Escape")
        expect(menu).to_be_hidden()
        expect(page.locator(".save-status")).to_have_text("已保存")
        page.reload()
        expect(body.get_by_role("checkbox", name="未完成：买一把吉他")).to_be_visible()

    def test_phone_opens_records_as_pages(self):
        page = self.page
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(f"{self.origin}/#/dreams")
        page.get_by_role("region", name="理想清单").get_by_role("button", name="新建理想").first.click()
        expect(page).to_have_url(re.compile(r"#/dreams/new$"))
        title = page.get_by_role("textbox", name="理想名称")
        expect(title).to_be_focused()
        title.press_sequentially("去冰岛看极光")
        title.press("Enter")
        expect(page).to_have_url(re.compile(r"#/dreams/1$"))
        expect(title).to_be_focused()
        back = page.get_by_role("link", name="人生理想")
        back.click()
        record = page.get_by_role("link", name="去冰岛看极光")
        record.click()
        expect(page).to_have_url(re.compile(r"#/dreams/1$"))
        expect(page.get_by_role("heading", level=1)).to_be_focused()
        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)


if __name__ == "__main__":
    unittest.main()
