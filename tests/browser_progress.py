from datetime import date
import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, pick_date


class ProgressBrowserTest(BrowserTest):
    today = date(2026, 11, 30)

    def test_daily_progress_combines_checklist_exercise_and_month_end_review(self):
        self.create("actions", title="借书")
        self.create("health-schedules", name="晨间散步", startsOn=self.today.isoformat(), intervalDays=0)
        self.create("wealth-items", name="储蓄", kind="asset")
        page = self.page
        self.go("/")
        bar = page.get_by_role("progressbar", name="事项完成进度")
        self.expect_progress(bar, 0, 3)
        page.get_by_role("checkbox", name="为「借书」标记完成").click()
        self.expect_progress(bar, 1, 3)
        page.get_by_role("checkbox", name="为「晨间散步」标记完成").click()
        dialog = self.dialog("完成运动")
        dialog.get_by_label("运动时长（分钟）").fill("30")
        self.submit(dialog, "保存运动结果")
        self.expect_progress(bar, 2, 3)

        page.get_by_role("link", name="去盘点").click()
        page.get_by_role("textbox", name="储蓄").fill("500")
        self.button("确认盘点").click()
        expect(self.toast("11月盘点已确认")).to_be_visible()
        self.navigate("首页总览")
        self.expect_progress(bar, 3, 3)
        page.get_by_role("checkbox", name="将「借书」恢复为待完成").click()
        self.expect_progress(bar, 2, 3)
        page.reload()
        self.expect_progress(bar, 2, 3)
        pick_date(page, "查看日期", "2026-11-29")
        expect(page.get_by_role("heading", name="每日计划")).to_be_visible()
        expect(page.get_by_text("这一天还没有事项")).to_be_visible()
        expect(bar).to_have_count(0)

    def test_dream_progress_counts_linked_goals_across_years_and_follows_changes(self):
        dream = self.create("dreams", title="演奏喜欢的曲子")
        self.create("annual-goals", dreamId=dream, year=2025, title="首次合奏", completed=True)
        goal = self.create("annual-goals", dreamId=dream, year=2026, title="学会曲目", target=3, achieved=2, unit="首")
        self.create("annual-goals", year=2026, title="完成独立项目", completed=True)
        page = self.page
        self.go(f"/dreams?dream={dream}")
        bar = page.get_by_role("progressbar", name="关联年度目标完成进度")
        card = self.region("理想清单").get_by_role("listitem").filter(has_text="演奏喜欢的曲子")
        self.expect_progress(bar, 1, 2)
        expect(card).to_contain_text("1/2 项目标完成")

        self.region("关联年度目标").get_by_role("link", name="学会曲目").click()
        expect(page).to_have_url(f"{self.origin}/#/annual-plan?year=2026&goal={goal}")
        self.button("编辑年度目标「学会曲目」").click()
        page.get_by_label("已达成值").fill("3")
        self.button("保存年度目标").click()
        self.region("学会曲目").get_by_role("link", name="演奏喜欢的曲子").click()
        self.expect_progress(bar, 2, 2)
        self.button("解除关联「首次合奏」").click()
        self.expect_progress(bar, 1, 1)
        page.reload()
        self.expect_progress(bar, 1, 1)


if __name__ == "__main__":
    unittest.main()
