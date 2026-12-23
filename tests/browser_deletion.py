import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest


class PlanningDeletionBrowserTest(BrowserTest):
    def test_cancel_then_delete_planning_records_and_reopen(self):
        page = self.page
        dream = self.create("dreams", title="巡演")
        annual = self.create("annual-goals", title="练两首现场曲", year=2026, dreamId=dream)
        month = self.create("month-goals", title="准备", month="2026-11", annualGoalId=annual)
        action = self.create("actions", title="准备曲目", kind="plan", date="2026-11-22", monthGoalId=month)
        self.go(f"/dreams?dream={dream}")
        self.button("删除「巡演」").click()
        question = self.dialog("删除「巡演」？")
        expect(question).to_contain_text("关联的年度目标会保留")
        self.button("取消", question).click()
        expect(question).to_have_count(0)
        expect(self.region("巡演")).to_be_visible()
        rejected = page.request.delete(f"{self.origin}/api/dreams/{dream}", headers={"Origin": "http://example.invalid"})
        self.assertEqual(rejected.status, 403)
        self.delete(self.button("删除「巡演」"), "巡演")
        expect(page.get_by_text("还没有人生理想", exact=True)).to_be_visible()

        self.go(f"/annual-plan?year=2026&month={month}")
        expect(self.region("练两首现场曲").get_by_role("link")).to_have_count(0)
        self.delete(self.button("删除「准备」"), "准备")
        expect(page.get_by_text("还没有月目标。")).to_be_visible()
        remaining = page.request.get(f"{self.origin}/api/actions/{action}").json()
        self.assertEqual(remaining["title"], "准备曲目")
        self.assertNotIn("kind", remaining)

        # A goal that takes month goals with it names them in a dialog that covers the page.
        self.create("month-goals", title="排练", month="2026-12", annualGoalId=annual)
        page.reload()
        self.button("删除「练两首现场曲」").click()
        question = page.get_by_role("alertdialog", name="删除「练两首现场曲」？")
        expect(question).to_contain_text("1 项月目标")
        expect(self.button("取消", question)).to_be_focused()
        self.button("删除", question).click()
        expect(page.get_by_text("本年还没有年度目标", exact=True)).to_be_visible()
        page.reload()
        expect(page.get_by_text("本年还没有年度目标", exact=True)).to_be_visible()


if __name__ == "__main__":
    unittest.main()
