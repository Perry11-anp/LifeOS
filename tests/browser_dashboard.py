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

    def test_day_panel_shows_progress_and_adds_from_the_top_of_the_list(self):
        first = self.create("actions", title="整理笔记")
        self.create("actions", title="归还图书")
        self.page.goto(self.origin)
        panel = self.page.get_by_role("region", name="今日事项")
        progress = panel.get_by_role("progressbar", name="今日事项完成进度")
        expect(progress).to_have_attribute("aria-valuetext", "已完成 0 / 2 项")
        expect(panel.get_by_text("0 / 2", exact=True)).to_be_visible()

        composer = panel.get_by_role("form", name="新增事项")
        first_row = self.page.locator(f"#daily-action-{first['id']}")
        self.assertLess(composer.bounding_box()["y"], first_row.bounding_box()["y"])
        first_row.get_by_role("checkbox").click()
        expect(progress).to_have_attribute("aria-valuetext", "已完成 1 / 2 项")

        composer.get_by_role("textbox", name="事项名称").fill("预约体检")
        composer.get_by_role("button", name="添加事项").click()
        expect(panel.get_by_role("checkbox", name="为「预约体检」标记完成")).to_be_visible()
        expect(progress).to_have_attribute("aria-valuetext", "已完成 1 / 3 项")
        expect(self.page.get_by_role("region", name="事项概览")).to_have_count(0)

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

    def test_board_entries_keep_module_order_in_an_even_grid(self):
        page = self.page
        page.set_viewport_size({"width": 1440, "height": 900})
        self.create("annual-goals", year=2026, title="摄影练习")
        self.create("career-contacts", name="田老师", nextDate="2026-11-30")
        self.create("health-records", kind="weight", date=str(TODAY), value=7030)
        page.goto(self.origin)
        summaries = page.get_by_role("region", name="模块摘要")
        cards = summaries.locator(".summary-card")
        expect(cards).to_have_count(9)
        modules = cards.evaluate_all("cards => cards.map((card) => card.dataset.module)")
        self.assertEqual(modules, [
            "dreams", "annual-plan", "career", "health", "wealth", "practice", "learning", "hobbies", "moments",
        ])

        boxes = [cards.nth(index).bounding_box() for index in range(9)]
        grid = summaries.locator(".summary-grid").bounding_box()
        self.assertEqual({round(box["width"]) for box in boxes}, {round(boxes[0]["width"])})
        for row in range(3):
            first, *rest = boxes[row * 3:row * 3 + 3]
            for box in rest:
                self.assertEqual(box["y"], first["y"])
                self.assertEqual(box["height"], first["height"])
        self.assertAlmostEqual(boxes[2]["x"] + boxes[2]["width"], grid["x"] + grid["width"], delta=1)

        wealth = summaries.locator('[data-module="wealth"]')
        expect(wealth.get_by_text("暂无月度盘点", exact=True)).to_be_visible()
        expect(wealth).to_contain_text("填写第一次月度盘点")
        # A tile names its destination only when it opens something deeper than the module page.
        expect(summaries.locator('[data-module="career"]').get_by_text("查看跟进", exact=True)).to_be_visible()
        expect(summaries.locator('[data-module="annual-plan"] .summary-go-label')).to_have_count(0)
        summaries.locator('[data-module="practice"]').click()
        expect(page).to_have_url(f"{self.origin}/#/practice?record=new")

    def test_linked_action_keeps_source_with_the_row_actions_across_widths(self):
        page = self.page
        skill = self.create("skills", name="协作沟通")
        practice = self.create(
            "actions", kind="practice", title="主动和同事讨论问题并记录下一步安排", date=str(TODAY), skillId=skill["id"],
        )
        saved = page.request.patch(f"{self.origin}/api/actions/{practice['id']}", data={
            "result": {"minutes": 15, "practicedOn": str(TODAY)},
        })
        self.assertTrue(saved.ok, saved.text())
        temporary = self.create("actions", title="整理会议笔记")
        page.goto(self.origin)

        row = page.locator(f"#daily-action-{practice['id']}")
        actions = row.get_by_role("group", name="事项操作")
        source = actions.get_by_role("link", name="查看来源")
        title = row.get_by_text(practice["title"], exact=True)
        controls = [source, *(actions.get_by_role("button", name=name, exact=True) for name in (
            "更正练习结果", "改期", "更正", "设置关联", "删除事项",
        ))]
        expect(page.locator(f"#daily-action-{temporary['id']}").get_by_role("link", name="查看来源")).to_have_count(0)

        for width in (1920, 1440, 1024, 768, 390, 375, 320):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 844})
                # The sidebar collapses after the resize; measure once the layout has settled.
                page.wait_for_timeout(250)
                row_box = row.bounding_box()
                title_box = title.bounding_box()
                buttons = [control.bounding_box() for control in controls]
                self.assertEqual(buttons[-2]["y"], buttons[-1]["y"])
                for box in buttons:
                    self.assertGreaterEqual(box["x"], row_box["x"])
                    self.assertLessEqual(box["x"] + box["width"], row_box["x"] + row_box["width"])
                if width >= 768:
                    self.assertGreaterEqual(buttons[0]["x"], title_box["x"] + title_box["width"])
                    self.assertEqual({box["y"] for box in buttons}, {buttons[0]["y"]})
                    self.assertEqual({box["height"] for box in buttons}, {32})
                else:
                    self.assertGreaterEqual(buttons[0]["y"], title_box["y"] + title_box["height"])
                    self.assertTrue(all(min(box["width"], box["height"]) >= 44 for box in buttons))
                for previous, following in zip(buttons, buttons[1:]):
                    self.assertTrue(
                        following["y"] >= previous["y"] + previous["height"]
                        or following["x"] >= previous["x"] + previous["width"]
                    )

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
        actions = page.locator(f"#daily-action-{project['actionId']}").get_by_role("group", name="事项操作")
        source_link = actions.get_by_role("link", name="查看来源")
        source_link.scroll_into_view_if_needed()
        scroll_before = page.evaluate("window.scrollY")
        self.assertGreater(scroll_before, 0)

        source_link.focus()
        page.keyboard.press("Enter")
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

    def test_board_entries_are_read_with_the_settings_and_hidden_failures_stay_quiet(self):
        page = self.page
        response = page.request.patch(f"{self.origin}/api/settings", data={"homeSummaries": ["dreams", "career"]})
        self.assertTrue(response.ok, response.text())
        held_settings = []
        page.route("**/api/settings", lambda route: held_settings.append(route))
        page.route("**/api/hobbies", lambda route: route.fulfill(status=503, json={"error": "暂不可用"}))
        # The settings only choose which cards show, so the modules are requested before they arrive.
        with page.expect_request("**/api/career", timeout=5000):
            page.goto(self.origin)
        held_settings[0].continue_()
        summaries = page.get_by_role("region", name="模块摘要")
        expect(summaries.locator(".summary-card")).to_have_count(2)
        expect(summaries.get_by_role("alert")).to_have_count(0)

    def test_an_action_added_while_the_day_is_read_again_is_kept(self):
        page = self.page
        self.create("actions", title="整理笔记")
        page.goto(self.origin)
        panel = page.get_by_role("region", name="今日事项")
        expect(panel.get_by_text("整理笔记")).to_be_visible()
        navigation = page.get_by_role("navigation", name="主导航")
        navigation.get_by_role("link", name="人生理想", exact=True).click()
        expect(page.get_by_role("heading", name="人生理想", exact=True)).to_be_visible()

        # The day reopens from before at once. Its new read gets what the server had before the save below.
        stale = []

        def answer_late(route):
            if route.request.method == "GET" and not stale:
                stale.append((route, route.fetch()))
            else:
                route.fallback()

        page.route("**/api/actions", answer_late)
        navigation.get_by_role("link", name="首页总览", exact=True).click()
        composer = panel.get_by_role("form", name="新增事项")
        composer.get_by_role("textbox", name="事项名称").fill("预约体检")
        composer.get_by_role("button", name="添加事项").click()
        added = panel.get_by_role("checkbox", name="为「预约体检」标记完成")
        expect(added).to_be_visible()
        route, response = stale[0]
        with page.expect_request_finished(lambda request: request.method == "GET"
                                          and request.url.endswith("/api/actions") and request != route.request):
            route.fulfill(response=response)
        expect(added).to_be_visible()
        expect(panel.get_by_role("progressbar", name="今日事项完成进度")).to_have_attribute(
            "aria-valuetext", "已完成 0 / 2 项")

    def test_saved_board_choice_replaces_the_one_kept_from_before(self):
        page = self.page
        page.goto(self.origin)
        summaries = page.get_by_role("region", name="模块摘要")
        expect(summaries.locator(".summary-card")).to_have_count(9)
        navigation = page.get_by_role("navigation", name="主导航")
        navigation.get_by_role("link", name="数据与设置", exact=True).click()
        page.get_by_role("checkbox", name="健康管理").uncheck()
        page.get_by_role("button", name="保存首页摘要设置").click()
        expect(page.get_by_text("已保存首页摘要设置。")).to_be_visible()

        held = []
        page.route("**/api/settings", lambda route: held.append(route))
        navigation.get_by_role("link", name="首页总览", exact=True).click()
        # The boards wait for the saved choice instead of showing the one from before saving.
        expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
        expect(summaries.locator('[data-module="health"]')).to_have_count(0)
        held[0].continue_()
        expect(summaries.locator(".summary-card")).to_have_count(8)
        expect(summaries.locator('[data-module="health"]')).to_have_count(0)

    def test_dashboard_reflows_and_hides_disabled_board_entries(self):
        page = self.page
        page.set_viewport_size({"width": 1440, "height": 900})
        self.create("annual-goals", year=2026, title="摄影练习")
        self.create("career-contacts", name="田老师", nextDate="2026-11-30")
        self.create("health-records", kind="weight", date=str(TODAY), value=7030)
        page.goto(self.origin)
        panel = page.get_by_role("region", name="今日事项")
        summaries = page.get_by_role("region", name="模块摘要")
        cards = summaries.locator(".summary-card")
        expect(cards).to_have_count(9)
        annual = summaries.locator('[data-module="annual-plan"]')
        career = summaries.locator('[data-module="career"]')
        self.assertEqual(annual.bounding_box()["y"], career.bounding_box()["y"])
        self.assertAlmostEqual(annual.bounding_box()["width"], career.bounding_box()["width"], delta=0.5)
        expect(page.get_by_role("button", name="板块入口")).to_be_hidden()

        for width in (768, 390, 360, 320):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 790})
                self.assertTrue(page.evaluate(
                    "() => document.documentElement.scrollWidth === document.documentElement.clientWidth"
                ))
                first, second = cards.nth(0).bounding_box(), cards.nth(1).bounding_box()
                if width in (390, 360):
                    expect(page.get_by_role("button", name="板块入口")).to_be_visible()
                    self.assertEqual(first["y"], second["y"])
                    self.assertLess(first["width"], summaries.bounding_box()["width"] / 2)
                if width == 320:
                    self.assertGreater(second["y"], first["y"])
                    self.assertAlmostEqual(first["width"], summaries.bounding_box()["width"])

        response = page.request.patch(f"{self.origin}/api/settings", data={"homeSummaries": []})
        self.assertTrue(response.ok, response.text())
        page.reload()
        expect(panel.get_by_text("今天还没有事项。")).to_be_visible()
        empty_progress = panel.get_by_role("progressbar", name="今日事项完成进度")
        expect(empty_progress).to_have_attribute("aria-valuetext", "今天还没有事项。")
        self.assertLessEqual(empty_progress.bounding_box()["height"], 1)
        expect(summaries).to_have_count(0)
        expect(page.get_by_role("button", name="板块入口")).to_have_count(0)
