from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 30)


class ProgressBrowserTest(unittest.TestCase):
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
        return response.json()["id"]

    def navigate(self, label):
        self.page.get_by_role("navigation").get_by_role("link", name=label, exact=True).click()

    def test_daily_progress_combines_checklist_exercise_and_month_end_review(self):
        self.create("actions", title="借书")
        self.create("health-schedules", name="晨间散步", startsOn=TODAY.isoformat(), intervalDays=0)
        self.create("wealth-items", name="储蓄", kind="asset")
        page = self.page
        page.goto(self.origin)
        bar = page.get_by_role("progressbar", name="今日事项完成进度")
        expect(bar).to_have_attribute("max", "3")
        expect(bar).to_have_attribute("value", "0")
        page.get_by_role("checkbox", name="为「借书」标记完成").click()
        expect(bar).to_have_attribute("value", "1")
        exercise = page.get_by_role("listitem").filter(has_text="晨间散步")
        exercise.get_by_role("button", name="完成运动").click()
        exercise.get_by_label("实际时长（分钟）").fill("30")
        exercise.get_by_role("button", name="保存运动结果").click()
        expect(bar).to_have_attribute("value", "2")

        page.get_by_role("link", name="打开月度盘点").click()
        page.get_by_label("储蓄（元）").fill("500")
        page.get_by_role("button", name="确认盘点", exact=True).click()
        expect(page.get_by_text("月末盘点已确认。")).to_be_visible()
        self.navigate("首页总览")
        expect(bar).to_have_attribute("value", "3")
        page.get_by_role("checkbox", name="将「借书」恢复为待完成").click()
        expect(bar).to_have_attribute("value", "2")
        page.reload()
        expect(bar).to_have_attribute("value", "2")
        page.get_by_label("查看日期").fill("2026-11-29")
        history = page.get_by_role("progressbar", name="每日事项完成进度")
        expect(history).to_have_attribute("value", "0")
        expect(history).to_have_attribute("aria-valuetext", "这一天还没有事项。")

    def test_dream_progress_counts_linked_goals_across_years_and_follows_changes(self):
        dream = self.create("dreams", title="演奏喜欢的曲子")
        self.create("annual-goals", dreamId=dream, year=2025, title="首次合奏", completed=True)
        goal = self.create("annual-goals", dreamId=dream, year=2026, title="学会曲目", target=3, achieved=2, unit="首")
        self.create("annual-goals", year=2026, title="完成独立项目", completed=True)
        page = self.page
        page.goto(f"{self.origin}/#/dreams")
        bar = page.get_by_role("progressbar", name="演奏喜欢的曲子的目标进度")
        expect(bar).to_have_attribute("max", "2")
        expect(bar).to_have_attribute("value", "1")
        page.get_by_role("link", name="演奏喜欢的曲子").click()
        page.get_by_role("link", name="以整页打开").click()
        expect(page).to_have_url(f"{self.origin}/#/dreams/{dream}")
        expect(bar).to_have_attribute("value", "1")

        page.get_by_role("link", name="学会曲目 2026 年 · 进行中").click()
        expect(page).to_have_url(f"{self.origin}/#/annual-plan/{goal}?year=2026")
        achieved = page.get_by_label("已达成", exact=True)
        achieved.fill("3")
        achieved.press("Enter")
        expect(page.get_by_role("progressbar", name="学会曲目的年度成果进度")).to_have_attribute("value", "3")
        page.get_by_role("link", name="打开演奏喜欢的曲子").click()
        expect(bar).to_have_attribute("value", "2")
        page.get_by_role("button", name="解除关联：首次合奏").click()
        expect(bar).to_have_attribute("max", "1")
        page.reload()
        expect(bar).to_have_attribute("value", "1")
        expect(bar).to_have_attribute("max", "1")
