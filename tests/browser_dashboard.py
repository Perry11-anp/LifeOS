from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


class DashboardBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        self.page, external = local_page(browser, self.origin)
        self.addCleanup(self.assertEqual, external, [])

    def create(self, resource, **fields):
        response = self.page.request.post(f"{self.origin}/api/{resource}", data=fields)
        self.assertTrue(response.ok, response.text())
        return response.json()

    def test_today_widgets_show_progress_and_jump_to_the_pending_item(self):
        first = self.create("actions", title="整理笔记")
        second = self.create("actions", title="归还图书")
        self.page.goto(self.origin)
        overview = self.page.get_by_role("region", name="事项概览")
        progress = overview.get_by_role("progressbar", name="今日事项完成进度")
        expect(progress).to_have_attribute("aria-valuetext", "已完成 0 / 2 项")
        expect(overview.get_by_text("整理笔记", exact=True)).to_be_visible()
        overview.get_by_role("button", name="查看事项").click()
        row = self.page.locator(f"#daily-action-{first['id']}")
        expect(row).to_be_focused()

        row.get_by_role("checkbox").click()
        expect(progress).to_have_attribute("aria-valuetext", "已完成 1 / 2 项")
        expect(overview.get_by_text("归还图书", exact=True)).to_be_visible()
        overview.get_by_role("button", name="查看事项").click()
        row = self.page.locator(f"#daily-action-{second['id']}")
        expect(row).to_be_focused()
        row.get_by_role("checkbox").click()
        expect(overview.get_by_text("所有事项已完成")).to_be_visible()
        overview.get_by_role("button", name="新增事项").click()
        expect(self.page.get_by_role("textbox", name="事项名称")).to_be_focused()

    def test_featured_cards_use_real_data_and_open_the_matching_records(self):
        page = self.page
        page.set_viewport_size({"width": 390, "height": 790})
        self.create("annual-goals", year=2025, title="往年目标", completed=True)
        self.create("annual-goals", year=2026, title="完成的年度目标", completed=True)
        annual = self.create("annual-goals", year=2026, title="摄影练习")
        goal = self.create("month-goals", annualGoalId=annual["id"], month="2026-11", title="熟悉自然光")
        self.create("career-contacts", name="下月联系", nextDate="2026-12-01")
        contact = self.create("career-contacts", name="田老师", nextDate="2026-11-21")
        direction = self.create("learning-directions", name="摄影")
        resource = self.create(
            "learning-resources", directionId=direction["id"], name="摄影基础", kind="book", status="active",
        )
        self.create(
            "learning-resources", directionId=direction["id"], name="光圈入门", kind="book", status="completed",
        )
        page.goto(self.origin)
        summaries = page.get_by_role("region", name="模块摘要")
        page.get_by_role("button", name="板块入口").click()
        expect(summaries).to_be_focused()

        annual_card = summaries.locator('[data-module="annual-plan"]')
        annual_progress = annual_card.get_by_role("progressbar", name="年度目标完成进度")
        expect(annual_progress).to_have_attribute("value", "1")
        expect(annual_progress).to_have_attribute("max", "2")
        annual_card.click()
        expect(page).to_have_url(f"{self.origin}/#/annual-plan?year=2026&month={goal['id']}")
        expect(page.get_by_role("heading", name="熟悉自然光", exact=True)).to_be_in_viewport()
        page.go_back()

        career_card = summaries.locator('[data-module="career"]')
        expect(career_card.get_by_text("跟进已逾期", exact=True)).to_be_visible()
        expect(career_card.locator("time")).to_have_attribute("datetime", "2026-11-21")
        career_card.click()
        expect(page).to_have_url(f"{self.origin}/#/career?contact={contact['id']}&action={contact['actionId']}")
        expect(page.get_by_role("heading", name="田老师", exact=True)).to_be_in_viewport()
        page.go_back()

        learning_card = summaries.locator('[data-module="learning"]')
        expect(learning_card.get_by_text("摄影基础", exact=True)).to_be_visible()
        learning_progress = learning_card.get_by_role("progressbar", name="学习资料完成进度")
        expect(learning_progress).to_have_attribute("value", "1")
        expect(learning_progress).to_have_attribute("max", "2")
        learning_card.click()
        expect(page).to_have_url(f"{self.origin}/#/learning?resource={resource['id']}")
        expect(page.get_by_role("heading", name="摄影基础", exact=True)).to_be_in_viewport()

    def test_source_return_restores_historical_plan_date_scroll_and_focus(self):
        page = self.page
        page.set_viewport_size({"width": 390, "height": 790})
        historical = "2026-11-21"
        for index in range(8):
            action = self.create("actions", title=f"历史事项 {index}")
            moved = page.request.patch(f"{self.origin}/api/actions/{action['id']}", data={"date": historical})
            self.assertTrue(moved.ok, moved.text())
        project = self.create(
            "career-projects", name="个人作品集", nextStep="确认作品集安排", actionDate=historical,
        )
        project_url = f"{self.origin}/#/career?project={project['id']}"
        return_button = page.get_by_role("button", name="返回计划", exact=True)
        project_heading = page.get_by_role("heading", name="个人作品集", exact=True)
        page.goto(project_url)
        expect(project_heading).to_be_visible()
        expect(return_button).to_have_count(0)

        page.goto(f"{self.origin}/#/")
        plan_date = page.get_by_label("查看日期")
        plan_date.fill(historical)
        source_link = page.locator(f"#daily-action-{project['actionId']}").get_by_role("link", name="查看来源")
        source_link.scroll_into_view_if_needed()
        scroll_before = page.evaluate("window.scrollY")
        self.assertGreater(scroll_before, 0)

        source_link.click()
        expect(page).to_have_url(project_url)
        expect(project_heading).to_be_in_viewport()
        return_button.click()
        expect(plan_date).to_have_value(historical)
        expect(source_link).to_be_focused()
        self.assertEqual(page.evaluate("window.scrollY"), scroll_before)

        source_link.click()
        expect(project_heading).to_be_in_viewport()
        page.go_back()
        expect(plan_date).to_have_value(historical)
        expect(source_link).to_be_focused()
        self.assertEqual(page.evaluate("window.scrollY"), scroll_before)

    def test_dashboard_reflows_and_hides_disabled_board_entries(self):
        page = self.page
        page.set_viewport_size({"width": 1440, "height": 900})
        page.goto(self.origin)
        overview = page.get_by_role("region", name="事项概览")
        summaries = page.get_by_role("region", name="模块摘要")
        cards = summaries.locator(".summary-card")
        expect(cards).to_have_count(9)
        annual = summaries.locator('[data-module="annual-plan"]')
        career = summaries.locator('[data-module="career"]')
        self.assertEqual(annual.bounding_box()["y"], career.bounding_box()["y"])
        self.assertGreater(annual.bounding_box()["width"], career.bounding_box()["width"] * 1.5)
        self.assertLess(
            overview.locator(".overview-progress").bounding_box()["y"],
            overview.locator(".overview-next").bounding_box()["y"],
        )

        for width in (768, 390, 320):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 790})
                self.assertTrue(page.evaluate(
                    "() => document.documentElement.scrollWidth === document.documentElement.clientWidth"
                ))
                if width <= 390:
                    self.assertGreater(cards.last.bounding_box()["y"], cards.first.bounding_box()["y"])
                    self.assertAlmostEqual(cards.first.bounding_box()["width"], summaries.bounding_box()["width"])
                    self.assertGreater(
                        overview.locator(".overview-next").bounding_box()["y"],
                        overview.locator(".overview-progress").bounding_box()["y"],
                    )

        response = page.request.patch(f"{self.origin}/api/settings", data={"homeSummaries": []})
        self.assertTrue(response.ok, response.text())
        page.reload()
        expect(overview.get_by_text("今天还没有事项。")).to_be_visible()
        expect(summaries).to_have_count(0)
        expect(page.get_by_role("button", name="板块入口")).to_have_count(0)
