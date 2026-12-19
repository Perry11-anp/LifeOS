from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


class ActionDeletionBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        self.page, external = local_page(browser, self.origin)
        self.addCleanup(self.assertEqual, external, [])

    def create(self, endpoint, fields):
        response = self.page.request.post(f"{self.origin}/api/{endpoint}", data=fields)
        self.assertTrue(response.ok, response.text())
        return response.json()["id"]

    def test_delete_temporary_and_linked_learning_action_from_their_views(self):
        self.page.goto(self.origin)
        self.page.get_by_role("textbox", name="事项名称").fill("待删除的临时事项")
        self.page.get_by_role("button", name="添加事项").click()
        temporary = self.page.locator(".action-row").filter(has_text="待删除的临时事项")
        trigger = temporary.get_by_role("button", name="删除事项")
        dialog = self.page.get_by_role("alertdialog")
        for width in (390, 701, 1280):
            with self.subTest(width=width):
                height = 640
                self.page.set_viewport_size({"width": width, "height": height})
                trigger.scroll_into_view_if_needed()
                original = temporary.bounding_box()
                trigger.click()
                # The title names the record; the body states the consequence.
                expect(dialog).to_have_accessible_name("删除「待删除的临时事项」？")
                expect(dialog).to_have_accessible_description("删除后无法恢复。")
                self.assertTrue(dialog.evaluate("element => element.matches(':modal')"))
                box = dialog.bounding_box()
                self.assertAlmostEqual(box["x"] + box["width"] / 2, width / 2, delta=2)
                self.assertAlmostEqual(box["y"] + box["height"] / 2, height / 2, delta=2)
                self.assertEqual(temporary.bounding_box(), original)
                expect(dialog.get_by_role("button", name="取消", exact=True)).to_be_focused()
                self.page.keyboard.press("Escape")
                expect(dialog).to_have_count(0)
                expect(trigger).to_be_focused()
                expect(temporary).to_have_count(1)

        trigger.click()
        endpoint = f"{self.origin}/api/actions/*"
        self.page.route(endpoint, lambda route: route.fulfill(status=500, json={"error": "暂时无法删除"}))
        dialog.get_by_role("button", name="删除事项", exact=True).click()
        expect(dialog.get_by_role("alert")).to_have_text("暂时无法删除")
        self.page.unroute(endpoint)
        dialog.get_by_role("button", name="删除事项", exact=True).click()
        expect(dialog).to_have_count(0)
        expect(temporary).to_have_count(0)

        direction = self.create("learning-directions", {"name": "配色"})
        resource = self.create("learning-resources", {
            "name": "色彩入门", "directionId": direction, "kind": "book", "status": "active",
        })
        action = self.create("actions", {
            "kind": "learning", "date": str(TODAY), "resourceId": resource, "title": "复习笔记",
        })
        self.page.goto(f"{self.origin}/#/learning/learning-resources/{resource}")
        row = self.page.get_by_role("listitem").filter(has_text="复习笔记")
        row.get_by_role("button", name="删除事项").click()
        expect(dialog.get_by_text("该行动会同时从来源页和每日计划移除。")).to_be_visible()
        dialog.get_by_role("button", name="删除事项", exact=True).click()
        expect(row).to_have_count(0)
        self.page.reload()
        expect(self.page.get_by_role("heading", name="色彩入门", level=1)).to_be_visible()
        expect(row).to_have_count(0)
        self.page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
        expect(self.page.get_by_text("今天还没有事项。")).to_be_visible()
        self.assertEqual(self.page.request.get(f"{self.origin}/api/actions/{action}").status, 404)

    def test_focus_stays_in_the_list_after_a_keyboard_delete(self):
        # Focus moves to the next row, else the previous one, else the list heading (DESIGN.md §5).
        for title in ("A 事项", "B 事项", "C 事项"):
            self.create("actions", {"title": title})
        self.page.set_viewport_size({"width": 1280, "height": 800})
        self.page.goto(self.origin)
        rows = self.page.locator(".action-row")
        expect(rows).to_have_count(3)
        dialog = self.page.get_by_role("alertdialog")

        def delete(title):
            rows.filter(has_text=title).get_by_role("button", name="删除事项").focus()
            self.page.keyboard.press("Enter")
            expect(dialog.get_by_role("button", name="取消", exact=True)).to_be_focused()
            self.page.keyboard.press("Tab")
            self.page.keyboard.press("Enter")
            expect(rows.filter(has_text=title)).to_have_count(0)

        delete("B 事项")
        expect(rows.filter(has_text="C 事项").get_by_role("checkbox")).to_be_focused()
        delete("C 事项")
        expect(rows.filter(has_text="A 事项").get_by_role("checkbox")).to_be_focused()
        delete("A 事项")
        expect(self.page.get_by_role("heading", name="事项", exact=True)).to_be_focused()

    def test_delete_practice_and_skill_updates_history_and_daily_plan(self):
        piano = self.create("skills", {"name": "钢琴"})
        violin = self.create("skills", {"name": "小提琴"})
        first = self.create("actions", {
            "kind": "practice", "date": str(TODAY), "skillId": piano, "title": "慢练音阶",
            "result": {"minutes": 10, "feedback": "手型更稳定", "practicedOn": str(TODAY)},
        })
        scheduled = self.create("actions", {
            "kind": "practice", "date": str(TODAY), "skillId": piano, "title": "指法练习",
        })
        retained = self.create("actions", {
            "kind": "practice", "date": str(TODAY), "skillId": violin, "title": "长弓练习",
        })
        self.page.goto(f"{self.origin}/#/practice/{piano}")
        dialog = self.page.get_by_role("alertdialog")
        record = self.page.get_by_role("listitem").filter(has_text="慢练音阶")
        record.get_by_role("button", name="「慢练音阶」的更多操作").click()
        self.page.get_by_role("menuitem", name="删除练习").click()
        expect(dialog.get_by_text("练习结果也会删除", exact=False)).to_be_visible()
        dialog.get_by_role("button", name="删除练习", exact=True).click()
        expect(record).to_have_count(0)
        progress = self.page.get_by_role("progressbar", name="钢琴的练习进度")
        expect(progress).to_have_attribute("aria-valuetext", "已完成 0 / 1 次")

        self.page.get_by_role("button", name="更多操作", exact=True).click()
        self.page.get_by_role("menuitem", name="删除技能").click()
        expect(dialog.get_by_text("这个技能的全部练习安排和结果也会删除", exact=False)).to_be_visible()
        dialog.get_by_role("button", name="删除技能", exact=True).click()
        skills = self.page.get_by_role("region", name="技能", exact=True)
        expect(skills.get_by_role("link", name="小提琴")).to_be_visible()
        self.page.reload()
        expect(skills.get_by_role("link", name="钢琴")).to_have_count(0)
        self.page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
        expect(self.page.get_by_role("listitem").filter(has_text="长弓练习")).to_be_visible()
        expect(self.page.get_by_role("listitem").filter(has_text="指法练习")).to_have_count(0)
        self.assertEqual(self.page.request.get(f"{self.origin}/api/actions/{first}").status, 404)
        self.assertEqual(self.page.request.get(f"{self.origin}/api/actions/{scheduled}").status, 404)
        self.assertTrue(self.page.request.get(f"{self.origin}/api/actions/{retained}").ok)
