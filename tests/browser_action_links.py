from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


class ActionLinkBrowserTest(unittest.TestCase):
    def test_home_and_source_can_choose_the_same_existing_action(self):
        with TemporaryDirectory() as directory:
            server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
            with serving(server) as origin, isolated_browser() as browser:
                page, external = local_page(browser, origin)
                page.set_default_timeout(5000)
                page.goto(origin)

                def create(endpoint, fields):
                    response = page.request.post(f"{origin}/api/{endpoint}", data=fields)
                    self.assertTrue(response.ok, response.text())
                    return response.json()["id"]

                direction = create("learning-directions", {"name": "色彩"})
                resource = create("learning-resources", {
                    "directionId": direction, "name": "配色笔记", "kind": "book", "status": "active",
                })
                project = create("career-projects", {"name": "项目甲"})
                contact = create("career-contacts", {"name": "同学甲"})
                hobby = create("hobbies", {"name": "摄影"})
                nav = page.get_by_role("navigation")
                cases = (
                    ("事业发展", f"career?project={project}", "项目甲", "事业发展 · 项目"),
                    ("事业发展", f"career?contact={contact}", "同学甲", "事业发展 · 人脉"),
                    ("终身学习", f"learning?resource={resource}", "色彩 · 配色笔记", "终身学习"),
                    ("兴趣爱好", f"hobbies?hobby={hobby}", "摄影", "兴趣爱好"),
                )
                for index, (module, path, option, source) in enumerate(cases):
                    with self.subTest(module=module, source=source):
                        title = f"保留同一事项 {index}"
                        page.get_by_label("事项名称").fill(title)
                        page.get_by_role("button", name="添加事项").click()
                        row = page.get_by_role("listitem").filter(has_text=title)
                        expect(row).to_have_count(1)
                        page.goto(f"{origin}/#/{path}")
                        page.get_by_role("button", name="关联已有每日事项").click()
                        page.get_by_role("combobox", name="已有每日事项").select_option(label=f"{TODAY} · {title}")
                        page.get_by_role("button", name="保存事项关联").click()
                        expect(page.get_by_role("button", name="解除事项关联")).to_be_visible()
                        nav.get_by_role("link", name="首页总览").click()
                        expect(row.get_by_text(source, exact=True)).to_be_visible()
                        row.get_by_role("link", name="查看来源").click()
                        expect(page.get_by_role("heading", name=module, exact=True)).to_be_visible()
                        unlink = page.get_by_role("button", name="解除事项关联")
                        unlink.click()
                        expect(unlink).to_have_count(0)
                        nav.get_by_role("link", name="首页总览").click()
                        expect(row.get_by_text("临时事项", exact=True)).to_be_visible()
                        row.get_by_role("button", name="设置关联").click()
                        row.get_by_role("combobox", name="事项来源").select_option(label=option)
                        row.get_by_role("button", name="保存事项关联").click()
                        expect(row.get_by_text(source, exact=True)).to_be_visible()
                        page.reload()
                        expect(row.get_by_text(source, exact=True)).to_be_visible()
                        row.get_by_role("link", name="查看来源").click()
                        expect(page.get_by_role("button", name="解除事项关联")).to_be_visible()
                        nav.get_by_role("link", name="首页总览").click()
                self.assertEqual(external, [])

    def test_home_can_reassign_completed_practice_without_losing_result(self):
        with TemporaryDirectory() as directory:
            server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
            with serving(server) as origin, isolated_browser() as browser:
                page, _ = local_page(browser, origin)

                def create(endpoint, fields):
                    response = page.request.post(f"{origin}/api/{endpoint}", data=fields)
                    self.assertTrue(response.ok, response.text())
                    return response.json()["id"]

                original = create("skills", {"name": "钢琴"})
                create("skills", {"name": "小提琴"})
                goal = create("annual-goals", {"year": TODAY.year, "title": "演奏一首曲子"})
                create("month-goals", {"annualGoalId": goal, "month": "2026-11", "title": "练第一段"})
                practice = create("actions", {
                    "kind": "practice", "title": "慢练旋律", "date": str(TODAY), "skillId": original,
                })
                saved = page.request.patch(f"{origin}/api/actions/{practice}", data={
                    "result": {"minutes": 15, "practicedOn": str(TODAY), "feedback": "音准更稳定"},
                })
                self.assertTrue(saved.ok, saved.text())
                page.goto(origin)
                row = page.get_by_role("listitem").filter(has_text="慢练旋律")
                row.get_by_role("button", name="设置关联").click()
                row.get_by_role("combobox", name="关联技能").select_option(label="小提琴")
                row.get_by_role("combobox", name="关联月目标").select_option(label="2026-11 · 练第一段")
                row.get_by_role("button", name="保存事项关联").click()
                expect(row.get_by_text("15 分钟", exact=False)).to_be_visible()
                row.get_by_role("link", name="查看来源").click()
                expect(page.get_by_text("音准更稳定", exact=True).first).to_be_visible()
                expect(page.get_by_role("heading", name="小提琴 · 练习概况")).to_be_visible()
                page.get_by_role("link", name="查看月目标").click()
                expect(page.get_by_role("heading", name="练第一段", exact=True)).to_be_visible()
