from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


class FiguresBrowserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
        self.origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        self.page, external = local_page(browser, self.origin, viewport={"width": 1440, "height": 900})
        self.addCleanup(self.assertEqual, external, [])

    def send(self, method, resource, **fields):
        response = getattr(self.page.request, method)(f"{self.origin}/api/{resource}", data=fields)
        self.assertTrue(response.ok, response.text())
        return response.json()

    def test_health_overview_leads_with_weight_change_and_weekly_sleep_and_exercise(self):
        page = self.page
        page.goto(f"{self.origin}/#/health")
        expect(page.get_by_role("heading", name="活动安排")).to_be_visible()
        expect(page.get_by_role("region", name="健康概览")).to_have_count(0)

        for day, value in (("2026-11-08", 7210), ("2026-11-15", 7100), ("2026-11-22", 7030)):
            self.send("post", "health-records", kind="weight", date=day, value=value)
        for day, value in (("2026-11-14", 300), ("2026-11-20", 420), ("2026-11-21", 480)):
            self.send("post", "health-records", kind="sleep", date=day, value=value)
        self.send("post", "health-records", kind="exercise", name="跑步", date="2026-11-21", value=30)
        page.reload()

        overview = page.get_by_role("region", name="健康概览")
        expect(overview.locator(".stat-hero")).to_have_text("70.3公斤")
        expect(overview).to_contain_text("较 2026-11-15 −0.7 公斤")
        expect(overview).to_contain_text("记录于 2026-11-22")
        expect(overview).to_contain_text("7 小时 30 分")
        expect(overview).to_contain_text("2 晚记录")
        expect(overview).to_contain_text("30分钟")
        expect(overview.get_by_role("img", name="体重趋势")).to_be_visible()
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth"))

    def test_wealth_summary_leads_with_net_worth_change_trend_and_month_surplus(self):
        page = self.page
        savings = self.send("post", "wealth-items", name="储蓄", kind="asset")["id"]
        card = self.send("post", "wealth-items", name="信用卡", kind="liability")["id"]
        page.goto(f"{self.origin}/#/wealth")
        summary = page.get_by_role("region", name="2026 年汇总")
        expect(summary).to_contain_text("暂无已确认盘点")
        expect(summary.get_by_role("img")).to_have_count(0)

        for month, balance, debt in (("2026-08", 5000000, 200000), ("2026-10", 5600000, 100000)):
            self.send("patch", "wealth-review", month=month, operation="confirm",
                      balances={str(savings): balance, str(card): debt})
        self.send("patch", "wealth-cash-flow", month="2026-11", income=1500000, expenses=900000)
        page.reload()

        expect(summary.locator(".stat-hero")).to_have_text("¥55,000.00")
        expect(summary).to_contain_text("较 8 月 +¥7,000.00")
        expect(summary.locator(".stat-delta")).to_have_class("stat-delta is-up")
        expect(summary.get_by_role("img", name="净资产趋势：8 月 ¥48,000.00，10 月 ¥55,000.00")).to_be_visible()
        expect(summary).to_contain_text("11 月结余")
        expect(summary).to_contain_text("¥6,000.00")
        expect(summary).to_contain_text("收入 ¥15,000.00")

        trend = summary.get_by_role("img", name="净资产趋势", exact=False)
        box = trend.bounding_box()
        page.mouse.move(box["x"] + 2, box["y"] + box["height"] / 2)
        expect(summary.locator(".net-worth-tooltip")).to_have_text("8 月 · ¥48,000.00")
        page.mouse.move(box["x"] + box["width"] - 2, box["y"] + box["height"] / 2)
        expect(summary.locator(".net-worth-tooltip")).to_have_text("10 月 · ¥55,000.00")
        tooltip = summary.locator(".net-worth-tooltip").bounding_box()
        self.assertLessEqual(tooltip["x"] + tooltip["width"], summary.bounding_box()["x"] + summary.bounding_box()["width"])


if __name__ == "__main__":
    unittest.main()
