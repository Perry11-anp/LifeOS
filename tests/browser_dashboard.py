import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, PHONE, pick_date


MODULES = ["journal", "dreams", "annual-plan", "career", "health", "wealth", "practice", "learning", "hobbies", "moments"]


class DashboardBrowserTest(BrowserTest):
    page_options = {"viewport": {"width": 1440, "height": 900}, "reduced_motion": "reduce"}

    def setUp(self):
        super().setUp()
        self.boards = self.region("板块入口")
        self.cards = self.boards.locator("[data-module]")

    def board(self, module):
        return self.boards.locator(f'[data-module="{module}"]')

    def test_the_day_shows_progress_and_adds_from_the_top_of_the_list(self):
        first = self.create("actions", title="整理笔记")
        self.create("actions", title="归还图书")
        self.go("/")
        day = self.region("事项")
        progress = day.get_by_role("progressbar", name="事项完成进度")
        self.expect_progress(progress, 0, 2)
        expect(day.get_by_text("0 / 2", exact=True)).to_be_visible()
        composer = day.get_by_role("form", name="新增事项")
        row = self.page.locator(f"#daily-action-{first}")
        self.assertLess(composer.bounding_box()["y"], row.bounding_box()["y"])
        row.get_by_role("checkbox").click()
        self.expect_progress(progress, 1, 2)
        composer.get_by_role("textbox", name="事项名称").fill("预约体检")
        self.button("添加事项", composer).click()
        expect(day.get_by_role("checkbox", name="为「预约体检」标记完成")).to_be_visible()
        self.expect_progress(progress, 1, 3)

    def test_boards_show_real_records_and_open_them(self):
        page = self.page
        self.create("annual-goals", year=2025, title="往年目标", completed=True)
        self.create("annual-goals", year=2026, title="完成的年度目标", completed=True)
        annual = self.create("annual-goals", year=2026, title="摄影练习")
        month = self.create("month-goals", annualGoalId=annual, month="2026-11", title="熟悉自然光")
        self.create("career-contacts", name="下月联系", nextDate="2026-12-01")
        contact = self.send("post", "career-contacts", name="田老师", nextDate="2026-11-21")
        direction = self.create("learning-directions", name="摄影")
        resource = self.create("learning-resources", directionId=direction, name="摄影基础", kind="book", status="active")
        self.create("learning-resources", directionId=direction, name="光圈入门", kind="book", status="completed")
        page = self.page = self.open_page("/", **PHONE)
        self.boards = self.region("板块入口")

        self.expect_progress(self.board("annual-plan").get_by_role("progressbar", name="年度目标完成进度"), 1, 2)
        self.board("annual-plan").click()
        expect(page).to_have_url(f"{self.origin}/#/annual-plan?year=2026&month={month}")
        expect(page.get_by_role("link", name="熟悉自然光", exact=True)).to_be_in_viewport()
        page.go_back()

        career = self.board("career")
        expect(career).to_contain_text("跟进已逾期")
        expect(career.locator("time")).to_have_attribute("datetime", "2026-11-21")
        career.click()
        expect(page).to_have_url(f"{self.origin}/#/career?contact={contact['id']}&action={contact['actionId']}")
        expect(self.region("田老师")).to_be_in_viewport()
        page.go_back()

        learning = self.board("learning")
        expect(learning).to_contain_text("摄影基础")
        self.expect_progress(learning.get_by_role("progressbar", name="学习资料完成进度"), 1, 2)
        learning.click()
        expect(page).to_have_url(f"{self.origin}/#/learning?resource={resource}")
        expect(self.region("摄影基础")).to_be_in_viewport()

    def test_boards_keep_their_order_in_an_even_grid(self):
        page = self.page
        self.create("annual-goals", year=2026, title="摄影练习")
        self.create("career-contacts", name="田老师", nextDate="2026-11-30")
        self.create("health-records", kind="weight", date=str(self.today), value=7030)
        self.go("/")
        expect(self.cards).to_have_count(len(MODULES))
        self.assertEqual(self.cards.evaluate_all("cards => cards.map((card) => card.dataset.module)"), MODULES)
        expect(self.board("wealth")).to_contain_text("暂无月度盘点")
        for width, columns in ((1440, 3), (768, 2), (390, 2), (320, 1)):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 844})
                page.wait_for_function(
                    "(columns) => getComputedStyle(document.querySelector('[data-module]').parentElement).gridTemplateColumns.split(' ').length === columns",
                    arg=columns,
                )
                # All at once: the page may still be gliding to its new width.
                boxes = self.cards.evaluate_all("cards => cards.map((card) => card.getBoundingClientRect().toJSON())")
                self.assertEqual(len({round(box["width"]) for box in boxes}), 1)
                for start in range(0, len(MODULES), columns):
                    row = boxes[start:start + columns]
                    self.assertEqual({(box["y"], box["height"]) for box in row}, {(row[0]["y"], row[0]["height"])})
        self.board("practice").click()
        expect(page).to_have_url(f"{self.origin}/#/practice?record=new")

    def test_going_back_to_the_plan_restores_its_day_scroll_and_focus(self):
        day = "2026-11-21"
        for index in range(8):
            action = self.create("actions", title=f"历史事项 {index}")
            self.send("patch", f"actions/{action}", date=day)
        project = self.create("career-projects", name="个人作品集", nextStep="确认作品集安排", actionDate=day)
        page = self.page = self.open_page(f"/career?project={project}", **PHONE)
        back = self.button("返回计划")
        expect(self.region("个人作品集")).to_be_visible()
        expect(back).to_have_count(0)

        self.go("/")
        pick_date(page, "查看日期", day)
        source = self.row("确认作品集安排").get_by_role("link", name="查看来源：事业发展 · 项目")
        source.scroll_into_view_if_needed()
        page.evaluate("window.scrollBy(0, 120)")
        before = page.evaluate("window.scrollY")
        self.assertGreater(before, 0)
        for leave, comeback in ((lambda: source.press("Enter"), back.click), (source.click, page.go_back)):
            leave()
            expect(page).to_have_url(f"{self.origin}/#/career?project={project}")
            expect(self.region("个人作品集")).to_be_in_viewport()
            comeback()
            expect(page.get_by_role("button", name="查看日期")).to_have_accessible_name("查看日期 11月21日")
            expect(source).to_be_focused()
            self.assertAlmostEqual(page.evaluate("window.scrollY"), before, delta=1)

    def test_boards_are_read_with_the_settings_and_hidden_failures_stay_quiet(self):
        page = self.page
        self.send("patch", "settings", homeSummaries=["dreams", "career"])
        held = []
        page.route("**/api/settings", lambda route: held.append(route))
        page.route("**/api/hobbies", lambda route: route.fulfill(status=503, json={"error": "暂不可用"}))
        # The settings only choose which boards show, so the modules are requested before they arrive.
        with page.expect_request("**/api/career", timeout=5000):
            self.go("/")
        held[0].continue_()
        expect(self.cards).to_have_count(2)
        expect(self.boards.get_by_role("alert")).to_have_count(0)

    def test_an_action_added_while_the_day_is_read_again_is_kept(self):
        page = self.page
        self.create("actions", title="整理笔记")
        self.go("/")
        expect(self.row("整理笔记")).to_be_visible()
        self.navigate("人生理想")
        expect(page.get_by_role("heading", name="人生理想", level=1)).to_be_visible()

        # The day reopens from before at once. Its new read gets what the server had before the save below.
        stale = []

        def answer_late(route):
            if route.request.method == "GET" and not stale:
                stale.append((route, route.fetch()))
            else:
                route.fallback()

        page.route("**/api/actions", answer_late)
        self.navigate("首页总览")
        page.get_by_role("textbox", name="事项名称").fill("预约体检")
        page.keyboard.press("Enter")
        added = page.get_by_role("checkbox", name="为「预约体检」标记完成")
        expect(added).to_be_enabled()
        route, response = stale[0]
        with page.expect_request_finished(lambda request: request.method == "GET"
                                          and request.url.endswith("/api/actions") and request != route.request):
            route.fulfill(response=response)
        expect(added).to_be_visible()
        self.expect_progress(page.get_by_role("progressbar", name="事项完成进度"), 0, 2)

    def test_a_board_choice_is_saved_at_once_and_replaces_the_one_from_before(self):
        page = self.page
        self.go("/")
        expect(self.cards).to_have_count(len(MODULES))
        self.navigate("数据与设置")
        with page.expect_response(lambda response: response.request.method == "PATCH"):
            page.get_by_role("switch", name="在首页显示健康管理").click()

        # The boards wait for the saved choice instead of showing the one from before.
        held = []
        page.route("**/api/settings", lambda route: held.append(route))
        self.navigate("首页总览")
        expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
        expect(self.board("health")).to_have_count(0)
        held[0].continue_()
        expect(self.cards).to_have_count(len(MODULES) - 1)
        expect(self.board("health")).to_have_count(0)

        page.unroute("**/api/settings")
        self.send("patch", "settings", homeSummaries=[])
        page.reload()
        expect(page.get_by_text("今天还没有事项", exact=True)).to_be_visible()
        expect(self.boards).to_have_count(0)


if __name__ == "__main__":
    unittest.main()
