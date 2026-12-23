import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest


class FiguresBrowserTest(BrowserTest):
    page_options = {"viewport": {"width": 1440, "height": 900}}

    def test_health_overview_leads_with_weight_change_and_weekly_sleep_and_exercise(self):
        page = self.page
        self.go("/health")
        expect(page.get_by_role("heading", name="活动安排")).to_be_visible()
        expect(self.region("健康概览")).to_have_count(0)

        for day, value in (("2026-11-08", 7210), ("2026-11-15", 7100), ("2026-11-22", 7030)):
            self.create("health-records", kind="weight", date=day, value=value)
        for day, value in (("2026-11-14", 300), ("2026-11-20", 420), ("2026-11-21", 480)):
            self.create("health-records", kind="sleep", date=day, value=value)
        self.create("health-records", kind="exercise", name="跑步", date="2026-11-21", value=30)
        page.reload()

        overview = self.region("健康概览")
        expect(overview).to_contain_text("70.3公斤")
        expect(overview).to_contain_text("较11月15日 −0.7 公斤")
        expect(overview).to_contain_text("记录于11月22日")
        expect(overview).to_contain_text("7 小时 30 分")
        expect(overview).to_contain_text("2 晚记录")
        expect(overview).to_contain_text("30 分钟")
        expect(overview.get_by_role("img", name="体重趋势")).to_be_visible()

        # Hours and minutes are entered as such, and the filter says which record the button adds.
        page.get_by_role("radio", name="睡眠", exact=True).check()
        self.button("记录健康数据").click()
        form = self.dialog("记录健康数据")
        expect(form.get_by_role("radio", name="睡眠", exact=True)).to_be_checked()
        form.get_by_role("spinbutton", name="小时").fill("6")
        form.get_by_role("spinbutton", name="分钟").fill("40")
        self.submit(form, "保存健康记录")
        expect(page.get_by_role("list", name="健康记录").get_by_role("listitem").first).to_contain_text("6 小时 40 分")

    def test_wealth_summary_leads_with_net_worth_change_trend_and_month_surplus(self):
        page = self.page
        savings = self.create("wealth-items", name="储蓄", kind="asset")
        card = self.create("wealth-items", name="信用卡", kind="liability")
        self.go("/wealth")
        summary = self.region("2026 年汇总")
        expect(summary).to_contain_text("暂无已确认盘点")
        expect(summary.get_by_role("img")).to_have_count(0)

        for month, balance, debt in (("2026-08", 5000000, 200000), ("2026-10", 5600000, 100000)):
            self.send("patch", "wealth-review", month=month, operation="confirm",
                      balances={str(savings): balance, str(card): debt})
        self.send("patch", "wealth-cash-flow", month="2026-11", income=1500000, expenses=900000)
        page.reload()

        expect(summary).to_contain_text("¥55,000.00")
        expect(summary).to_contain_text("较8月 +¥7,000.00")
        expect(summary).to_contain_text("11月结余")
        expect(summary).to_contain_text("¥6,000.00")
        expect(summary).to_contain_text("收入 ¥15,000.00")

        trend = summary.get_by_role("img", name="净资产趋势: 8月 ¥48,000.00 → 10月 ¥55,000.00")
        box = trend.bounding_box()
        chart = summary.get_by_role("figure", name="净资产趋势")
        for x, month, amount in ((2, "8月", "¥48,000.00"), (box["width"] - 2, "10月", "¥55,000.00")):
            page.mouse.move(box["x"] + x, box["y"] + box["height"] / 2)
            expect(chart.locator("figcaption")).to_have_text(f"净资产趋势{amount} · {month}")


if __name__ == "__main__":
    unittest.main()
