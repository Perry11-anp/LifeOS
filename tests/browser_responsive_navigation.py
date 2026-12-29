import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, PHONE


PAGES = ["/", "/journal", "/dreams", "/annual-plan", "/career", "/health", "/wealth", "/practice", "/learning", "/hobbies", "/moments", "/settings"]
MORE = {
    "成功日记": "/journal", "人生理想": "/dreams", "事业发展": "/career", "财富管理": "/wealth", "刻意练习": "/practice",
    "终身学习": "/learning", "兴趣爱好": "/hobbies", "重要时刻": "/moments", "数据与设置": "/settings",
}
OPEN, RAIL = 216, 60


class ResponsiveNavigationBrowserTest(BrowserTest):
    page_options = {"viewport": {"width": 1440, "height": 900}, "reduced_motion": "reduce"}

    def setUp(self):
        super().setUp()
        self.sidebar = self.page.locator("aside")
        self.tabs = self.page.get_by_role("navigation", name="底部导航")

    def expect_sidebar(self, expanded):
        toggle = self.button("收起侧栏" if expanded else "展开侧栏")
        expect(toggle).to_have_attribute("aria-expanded", str(expanded).lower())
        expect(self.sidebar).to_have_css("width", f"{OPEN if expanded else RAIL}px")
        expect(self.page.locator("main")).to_have_css("padding-left", f"{OPEN if expanded else RAIL}px")

    def resize(self, width, height=900):
        self.page.set_viewport_size({"width": width, "height": height})

    def test_pages_load_their_code_in_the_background(self):
        page = self.page
        self.go("/")
        views = ["JournalView", "DreamsView", "AnnualPlanView", "CareerView", "HealthView", "WealthView", "PracticeView",
                 "LearningView", "HobbiesView", "MomentsView"]
        page.wait_for_function(
            """(views) => views.every((view) => performance.getEntriesByType('resource')
                .some((entry) => new URL(entry.name).pathname.startsWith(`/assets/${view}-`)))""",
            arg=views,
        )
        # A first visit then waits only for the page's data.
        scripts = []
        page.on("request", lambda request: scripts.append(request.url) if request.resource_type == "script" else None)
        self.navigate("人生理想")
        expect(page.get_by_text("还没有人生理想", exact=True)).to_be_visible()
        self.assertEqual(scripts, [])

    def test_code_that_a_new_release_took_away_offers_to_reload(self):
        page = self.page
        page.route("**/assets/CareerView-*", lambda route: route.abort())
        self.go("/")
        expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
        self.navigate("事业发展")
        notice = self.toast("这部分内容没有加载成功，请刷新页面。")
        expect(notice).to_be_visible()
        page.unroute("**/assets/CareerView-*")
        page.evaluate("window.before = true")
        self.button("刷新页面", notice).click()
        page.wait_for_function("!window.before")
        expect(page.get_by_role("heading", name="事业发展", level=1)).to_be_visible()

    def test_reopened_pages_show_their_earlier_data_while_reading_again(self):
        page = self.page
        self.create("career-projects", name="作品集网站")
        self.go("/career")
        expect(self.region("作品集网站")).to_be_visible()
        with page.expect_response("**/api/career"):
            self.navigate("首页总览")
        self.create("career-projects", name="摄影展")
        held = []
        page.route("**/api/career", lambda route: held.append(route))
        self.navigate("事业发展")
        expect(self.region("作品集网站")).to_be_visible()
        expect(page.get_by_text("摄影展")).to_have_count(0)
        self.assertEqual(len(held), 1)
        held[0].continue_()
        expect(page.get_by_role("link", name="摄影展")).to_be_visible()

    def test_the_sidebar_folds_without_moving_an_icon_and_keeps_the_choice(self):
        page = self.page
        self.go("/")
        for width, expanded in ((1920, True), (1280, True), (1279, False), (768, False)):
            with self.subTest(width=width):
                self.resize(width)
                self.expect_sidebar(expanded)
        self.resize(1440)
        self.expect_sidebar(True)
        draft = page.get_by_role("textbox", name="事项名称")
        draft.fill("侧栏切换时保留的草稿")

        icons = """() => [...document.querySelectorAll('header button svg, aside a svg')].map((icon) => {
            const { x, y, width } = icon.getBoundingClientRect()
            return [x + width / 2, y]
        }).filter(([x]) => x < 60)"""
        before = page.evaluate(icons)
        self.assertEqual(len(before), 13)
        self.assertEqual({center for center, _ in before}, {RAIL / 2})
        page.keyboard.press("Control+b")
        self.expect_sidebar(False)
        self.assertEqual(page.evaluate(icons), before)
        expect(draft).to_have_value("侧栏切换时保留的草稿")
        # In the rail a tooltip names the page.
        self.sidebar.get_by_role("link", name="人生理想").hover()
        expect(page.get_by_role("tooltip")).to_have_text("人生理想")

        page.reload()
        self.expect_sidebar(False)
        self.button("展开侧栏").click()
        self.resize(1024)
        page.reload()
        self.expect_sidebar(True)

    def test_a_phone_on_its_side_keeps_clear_of_the_camera(self):
        page = self.page
        page.set_viewport_size({"width": 844, "height": 390})
        self.go("/")
        home = page.locator("aside").get_by_role("link", name="首页总览")
        parts = [self.button("展开侧栏"), home, page.get_by_role("heading", name="今日计划")]
        before = [part.bounding_box()["x"] for part in parts]
        plus = self.button("新建")
        right = plus.bounding_box()["x"]
        page.evaluate("""() => {
            document.documentElement.style.setProperty('--safe-left', '48px')
            document.documentElement.style.setProperty('--safe-right', '48px')
        }""")
        expect(page.locator("aside")).to_have_css("width", "108px")
        self.assertEqual([part.bounding_box()["x"] - x for part, x in zip(parts, before)], [48, 48, 48])
        self.assertEqual(plus.bounding_box()["x"], right - 48)

    def test_turning_a_tablet_swaps_the_sidebar_for_tabs_and_keeps_the_focus(self):
        self.resize(768, 1024)
        self.go("/")
        self.sidebar.get_by_role("link", name="首页总览").focus()
        expect(self.tabs).to_have_count(0)
        self.resize(767, 1024)
        expect(self.sidebar).to_have_count(0)
        expect(self.tabs.get_by_role("link", name="首页")).to_be_focused()
        self.resize(768, 1024)
        expect(self.tabs).to_have_count(0)
        expect(self.sidebar.get_by_role("link", name="首页总览")).to_be_focused()

    def test_no_page_scrolls_sideways(self):
        """With records, on every width; long words and English labels included."""
        day = str(self.today)
        long = "Portfolio-https://example.com/photography/2026/night-series/final-selection-v12"
        self.create("actions", title=long)
        dream = self.create("dreams", title=long)
        goal = self.create("annual-goals", title=long, year=2026, dreamId=dream, unit="首", target=5, achieved=2)
        self.create("month-goals", annualGoalId=goal, month="2026-11", title=long)
        project = self.create("career-projects", name=long, nextStep=long, actionDate=day)
        self.create("career-todos", projectId=project, title=long)
        self.create("health-schedules", name=long, startsOn=day, intervalDays=7)
        self.create("health-records", kind="exercise", name=long, date=day, value=30)
        self.create("wealth-items", name=long, kind="asset")
        skill = self.create("skills", name=long)
        self.create("actions", kind="practice", title=long, date=day, skillId=skill)
        direction = self.create("learning-directions", name=long)
        self.create("learning-resources", directionId=direction, name=long, kind="book", status="active")
        self.create("hobby-entries", hobbyId=self.create("hobbies", name=long), name=long, kind="work", date=day)
        self.create("moments", title=long, year=2026)
        self.create("journal-entries", date=day, feeling=long, wins=long, other=long)
        page = self.page
        for locale in ("zh-CN", "en"):
            self.go("/")
            page.evaluate("(locale) => localStorage.setItem('lifeos:locale', locale)", locale)
            page.reload()
            for path in PAGES:
                self.go(path)
                expect(page.locator("main section").first).to_be_visible()
                for width in (320, 390, 701, 768, 1024):
                    self.resize(width)
                    with self.subTest(locale=locale, path=path, width=width):
                        page.wait_for_function("(width) => document.documentElement.scrollWidth <= width", arg=width, timeout=2000)


class PhoneNavigationBrowserTest(BrowserTest):
    page_options = {**PHONE, "reduced_motion": "reduce"}

    def setUp(self):
        super().setUp()
        self.tabs = self.page.get_by_role("navigation", name="底部导航")

    def test_tabs_lead_everywhere_and_stay_clear_of_the_home_indicator(self):
        page = self.page
        self.go("/")
        self.assertIn("viewport-fit=cover", page.locator('meta[name="viewport"]').get_attribute("content"))
        expect(page.locator("aside")).to_have_count(0)
        plus = self.button("新建", self.tabs)
        links = self.tabs.get_by_role("link")
        expect(links).to_have_text(["首页", "计划", "健康", "更多"])
        for control in (*links.all(), plus):
            self.expect_reach(control)
        box = plus.bounding_box()
        self.assertAlmostEqual(box["x"] + box["width"] / 2, 195, delta=1)

        expect(self.tabs).to_have_css("bottom", "12px")
        page.evaluate("document.documentElement.style.setProperty('--safe-bottom', '34px')")
        expect(self.tabs).to_have_css("bottom", "46px")
        page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        last = page.locator("[data-module]").last.bounding_box()
        self.assertLessEqual(last["y"] + last["height"], self.tabs.bounding_box()["y"])
        page.evaluate("window.scrollTo(0, 0)")

        for label, path, heading in (("计划", "/annual-plan", "年度计划"), ("健康", "/health", "健康管理"), ("更多", "/more", "更多")):
            tab = self.tabs.get_by_role("link", name=label)
            tab.tap()
            expect(page).to_have_url(f"{self.origin}/#{path}")
            expect(page.get_by_role("heading", name=heading, level=1)).to_be_visible()
            expect(tab).to_have_attribute("aria-current", "page")
        more = page.get_by_role("main").get_by_role("navigation", name="更多功能").get_by_role("link")
        expect(more).to_have_text(list(MORE))
        for link, path in zip(more.all(), MORE.values()):
            self.assertEqual(link.get_attribute("href"), f"#{path}")
            self.expect_reach(link)
        page.get_by_role("link", name="数据与设置").tap()
        expect(page.get_by_role("heading", name="数据与设置", level=1)).to_be_visible()
        # A page under 更多 still says where it belongs.
        expect(self.tabs.get_by_role("link", name="更多")).to_have_attribute("aria-current", "location")

    def test_the_bar_makes_way_on_the_way_down_and_comes_back(self):
        page = self.page
        for index in range(14):
            self.create("actions", title=f"事项 {index}")
        self.go("/")
        expect(self.row("事项 13")).to_be_visible()
        home = self.tabs.get_by_role("link", name="首页")
        unfold = self.tabs.locator("button[tabindex='-1']")
        expect(unfold).to_have_attribute("aria-hidden", "true")
        for top in (60, 120, 180):
            page.evaluate("(top) => window.scrollTo(0, top)", top)
            page.wait_for_timeout(40)
        expect(unfold).to_have_attribute("aria-hidden", "false")
        unfold.tap()
        expect(unfold).to_have_attribute("aria-hidden", "true")
        # Tapping the tab of the page itself goes back to its top.
        home.tap()
        page.wait_for_function("window.scrollY === 0")

    def test_plus_opens_every_new_form_from_anywhere(self):
        page = self.page
        plus = self.button("新建", self.tabs)
        sheet = self.dialog("新建")
        self.go("/annual-plan")
        plus.tap()
        expect(sheet.get_by_role("link")).to_have_text(["新增事项", "写成功日记", "新建年度目标", "添加健康记录", "记录重要时刻"])
        for link in sheet.get_by_role("link").all():
            self.expect_reach(link)
        self.button("关闭", sheet).tap()
        expect(sheet).to_have_count(0)

        def create(label):
            plus.tap()
            sheet.get_by_role("link", name=label).tap()
            expect(sheet).to_have_count(0)

        create("新增事项")
        draft = page.get_by_role("textbox", name="事项名称")
        expect(draft).to_be_focused()
        draft.fill("手机事项")
        self.button("添加事项").tap()
        checkbox = page.get_by_role("checkbox", name="为「手机事项」标记完成")
        self.expect_reach(checkbox)
        checkbox.tap()
        expect(page.get_by_role("checkbox", name="将「手机事项」恢复为待完成")).to_be_checked()

        create("写成功日记")
        form = self.dialog("写成功日记")
        form.get_by_label("今日核心感受").fill("踏实")
        self.submit(form, "保存日记")
        expect(self.region("2026年11月22日星期日")).to_contain_text("踏实")
        # Written already, the entry of today opens to be added to.
        create("写成功日记")
        form = self.dialog("编辑成功日记")
        expect(form.get_by_label("今日核心感受")).to_have_value("踏实")
        self.button("取消", form).tap()
        expect(form).to_have_count(0)

        create("新建年度目标")
        form = self.dialog("新建年度目标")
        form.get_by_label("年度目标名称").fill("手机目标")
        self.submit(form, "保存年度目标")
        expect(self.region("手机目标")).to_be_visible()
        # On the page itself, what is being looked at stays behind the form.
        address = page.url
        create("新建年度目标")
        expect(page).to_have_url(address)
        self.button("取消", form).tap()
        expect(form).to_have_count(0)

        create("添加健康记录")
        form = self.dialog("记录健康数据")
        form.get_by_label("体重（公斤）").fill("68.5")
        self.submit(form, "保存健康记录")
        expect(page.get_by_role("list", name="健康记录")).to_contain_text("68.5")
        create("记录重要时刻")
        form = self.dialog("记录重要时刻")
        form.get_by_label("时刻名称").fill("手机时刻")
        self.submit(form, "保存时刻")
        expect(self.row("手机时刻")).to_be_visible()

        # From another day, a new action goes to today.
        self.tabs.get_by_role("link", name="首页").tap()
        self.button("前一天").tap()
        expect(page.get_by_role("heading", name="每日计划")).to_be_visible()
        create("新增事项")
        expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
        expect(draft).to_be_focused()

    def test_the_sheet_keeps_and_returns_the_keyboard_focus(self):
        page = self.page
        self.go("/")
        plus = self.button("新建", self.tabs)
        self.tabs.get_by_role("link", name="计划").focus()
        page.keyboard.press("Tab")
        expect(plus).to_be_focused()
        self.assertNotEqual(plus.evaluate("(button) => getComputedStyle(button).outlineStyle"), "none")
        sheet = self.dialog("新建")
        for close in (lambda: page.keyboard.press("Escape"), lambda: page.mouse.click(12, 200)):
            page.keyboard.press("Enter")
            expect(sheet).to_be_visible()
            self.assertTrue(sheet.evaluate("(element) => element.contains(document.activeElement)"))
            close()
            expect(sheet).to_have_count(0)
            expect(plus).to_be_focused()


if __name__ == "__main__":
    unittest.main()
