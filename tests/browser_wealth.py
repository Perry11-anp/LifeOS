import re
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def navigate(page, label):
    page.get_by_role("navigation").get_by_role("link", name=label, exact=True).click()


def enter_cash_flow(page, income, expenses):
    page.get_by_label("本月收入（元）").fill(income)
    page.get_by_label("本月支出（元）").fill(expenses)
    page.get_by_role("button", name="保存收支").click()
    expect(page.get_by_text("本月收支已保存。")).to_be_visible()


def change_year(page, year):
    page.get_by_label("查看年份").fill(str(year))
    page.get_by_role("button", name="切换年份").click()
    expect(page.get_by_role("heading", name=f"{year} 年汇总")).to_be_visible()


def change_month(page, month):
    page.get_by_label("录入月份").select_option(month)
    expect(page.get_by_role("heading", name=f"{int(month[:4])} 年 {int(month[5:])} 月 · 月度录入")).to_be_visible()


def add_item(page, name, kind):
    page.get_by_label("项目名称", exact=True).fill(name)
    page.get_by_label("项目类别").select_option(kind)
    page.get_by_role("button", name="添加盘点项目").click()
    expect(page.get_by_label(f"{name}（元）")).to_be_visible()


class WealthBrowserTest(unittest.TestCase):
    def profile(self):
        return create_server(
            "127.0.0.1", 0, data_dir=Path(self.enterContext(TemporaryDirectory())),
            static_dir=STATIC, today=lambda: date(2026, 11, 30),
        )

    def test_year_switch_by_keyboard_keeps_focus_in_the_year_field(self):
        with serving(self.profile()) as origin, isolated_browser() as browser:
            page, _ = local_page(browser, origin)
            page.goto(f"{origin}/#/wealth")
            year = page.get_by_label("查看年份")
            expect(year).to_have_value("2026")
            # Only the scrolling table is a named region, so landmark lists show it once.
            expect(page.get_by_role("region", name="全年盘点表")).to_have_count(1)
            year.fill("2025")
            year.press("Enter")
            expect(page.get_by_role("heading", name="2025 年汇总")).to_be_visible()
            expect(year).to_be_focused()

    def test_delete_cash_review_stages_and_wealth_item(self):
        with serving(self.profile()) as origin, isolated_browser() as browser:
            page, external = local_page(browser, origin)
            page.goto(origin)
            navigate(page, "财富管理")
            # The confirmation names what it deletes, so match any of them.
            confirmation = page.get_by_role("alertdialog").get_by_role("button", name=re.compile("^删除"))
            month_progress = page.get_by_role("progressbar", name="本月财务事项进度")
            review_progress = page.get_by_role("progressbar", name="年度盘点确认进度")
            enter_cash_flow(page, "350", "120")
            expect(month_progress).to_have_attribute("value", "2")
            expect(month_progress).to_have_attribute("max", "3")
            add_item(page, "储蓄", "asset")
            add_item(page, "贷款", "liability")
            asset = page.get_by_label("储蓄（元）")
            asset.fill("500")
            page.get_by_label("贷款（元）").fill("100")
            page.get_by_role("button", name="确认盘点", exact=True).click()
            expect(page.get_by_text("月末盘点已确认。")).to_be_visible()
            expect(month_progress).to_have_attribute("value", "3")
            expect(review_progress).to_have_attribute("value", "1")

            asset.fill("600")
            page.get_by_role("button", name="保存盘点草稿").click()
            page.get_by_role("button", name="删除盘点草稿").click()
            confirmation.click()
            expect(asset).to_have_value("500")
            asset.fill("650")
            page.get_by_role("button", name="保存盘点草稿").click()
            page.get_by_role("button", name="删除已确认盘点").click()
            confirmation.click()
            expect(page.get_by_text("草稿待确认", exact=True)).to_be_visible()
            expect(month_progress).to_have_attribute("value", "2")
            expect(review_progress).to_have_attribute("value", "0")
            expect(asset).to_have_value("650")

            liability = page.get_by_role("group", name="剩余欠款")
            liability.get_by_role("button", name="删除项目").click()
            confirmation.click()
            expect(page.get_by_label("贷款（元）")).to_have_count(0)
            page.get_by_role("button", name="删除本月收支").click()
            confirmation.click()
            expect(page.get_by_label("本月收入（元）")).to_have_value("")
            expect(month_progress).to_have_attribute("value", "0")
            page.reload()
            expect(page.get_by_label("本月收入（元）")).to_have_value("")
            expect(page.get_by_label("本月支出（元）")).to_have_value("")
            expect(page.get_by_label("贷款（元）")).to_have_count(0)
            expect(asset).to_have_value("650")
            self.assertEqual(external, [])

    def test_a07_a09_a13_cash_flow_missing_zero_correction_and_complete_year(self):
        with serving(self.profile()) as origin, isolated_browser() as browser:
            page, external_requests = local_page(browser, origin)
            page.goto(origin)
            navigate(page, "财富管理")
            change_month(page, "2026-01")
            enter_cash_flow(page, "10000", "6000")
            expect(page.get_by_text("本月结余 ¥4,000.00")).to_be_visible()
            change_month(page, "2026-02")
            enter_cash_flow(page, "8000", "5000")

            summary = page.get_by_role("region", name="2026 年汇总")
            year_progress = page.get_by_role("progressbar", name="年度收支录入进度")
            expect(year_progress).to_have_attribute("value", "2")
            expect(year_progress).to_have_attribute("max", "12")
            for value in ("¥18,000.00", "¥11,000.00", "¥7,000.00"):
                expect(summary.get_by_text(value, exact=True)).to_be_visible()

            change_month(page, "2026-03")
            enter_cash_flow(page, "0", "0")
            expect(year_progress).to_have_attribute("value", "3")
            expect(summary.get_by_text("待补录月份 4、5、6、7、8、9、10、11、12 月")).to_be_visible()
            change_month(page, "2026-02")
            page.get_by_label("本月支出（元）").fill("4500")
            page.get_by_role("button", name="保存收支").click()
            expect(page.get_by_text("本月结余 ¥3,500.00")).to_be_visible()
            expect(summary.get_by_text("¥10,500.00", exact=True)).to_be_visible()
            expect(summary.get_by_text("¥7,500.00", exact=True)).to_be_visible()

            change_year(page, 2027)
            for month in range(1, 13):
                change_month(page, f"2027-{month:02}")
                enter_cash_flow(page, "8000", "5000")
            change_year(page, 2028)
            enter_cash_flow(page, "9000", "6000")
            change_year(page, 2027)
            summary = page.get_by_role("region", name="2027 年汇总")
            expect(year_progress).to_have_attribute("value", "12")
            for value in ("¥96,000.00", "¥60,000.00", "¥36,000.00"):
                expect(summary.get_by_text(value, exact=True)).to_be_visible()
            self.assertEqual(external_requests, [])

    def test_a08_a09_home_enters_same_month_and_confirmation_updates_summary(self):
        with serving(self.profile()) as origin, isolated_browser() as browser:
            page, external_requests = local_page(browser, origin)
            page.goto(origin)
            navigate(page, "财富管理")
            add_item(page, "储蓄", "asset")
            add_item(page, "房贷", "liability")
            change_year(page, 2025)
            change_month(page, "2025-12")
            page.get_by_label("储蓄（元）").fill("80000")
            page.get_by_label("房贷（元）").fill("20000")
            page.get_by_role("button", name="确认盘点", exact=True).click()
            expect(page.get_by_text("月末盘点已确认。")).to_be_visible()

            navigate(page, "首页总览")
            daily = page.get_by_role("region", name="今日事项", exact=True)
            expect(daily.get_by_text("11 月月底盘点", exact=True)).to_have_count(1)
            page.get_by_role("link", name="打开月度盘点").click()
            expect(page.get_by_label("录入月份")).to_have_value("2026-11")
            page.get_by_label("储蓄（元）").fill("98000")
            page.get_by_label("房贷（元）").fill("15000")
            page.get_by_role("button", name="确认盘点", exact=True).click()
            expect(page.get_by_text("月末盘点已确认。")).to_be_visible()
            navigate(page, "首页总览")
            expect(page.get_by_text("财富管理 · 已完成")).to_be_visible()
            wealth_card = page.locator('[data-module="wealth"]')
            expect(wealth_card).to_contain_text("¥83,000.00")
            expect(wealth_card).to_contain_text("2026 年 11 月盘点")

            navigate(page, "财富管理")
            expect(page.get_by_label("储蓄（元）")).to_have_value("98000")
            change_month(page, "2026-12")
            page.get_by_label("本月收入（元）").fill("0")
            page.get_by_role("button", name="保存收支").click()
            page.get_by_role("button", name="沿用上月已确认余额").click()
            expect(page.get_by_text("草稿待确认")).to_be_visible()
            expect(page.get_by_label("房贷（元）")).to_have_value("15000")
            page.get_by_label("储蓄（元）").fill("100000")
            page.get_by_role("button", name="保存盘点草稿").click()
            expect(page.get_by_text("盘点草稿已保存。")).to_be_visible()
            board = page.get_by_role("region", name="月度盘点看板")
            draft = board.get_by_role("region", name="有盘点草稿")
            expect(draft.get_by_role("link", name="12 月盘点")).to_be_visible()
            page.reload()
            expect(page.get_by_label("储蓄（元）")).to_have_value("100000")
            summary = page.get_by_role("region", name="2026 年汇总")
            expect(summary.get_by_text("最近确认的净资产")).to_be_visible()
            expect(summary.get_by_text("¥83,000.00")).to_be_visible()
            page.get_by_role("button", name="确认盘点", exact=True).click()
            confirmed = board.get_by_role("region", name="已确认", exact=True)
            expect(confirmed.get_by_role("link", name="12 月盘点")).to_contain_text("净资产 ¥85,000.00")
            confirmed.get_by_role("link", name="11 月盘点").click()
            expect(page.get_by_label("储蓄（元）")).to_have_value("98000")
            confirmed.get_by_role("link", name="12 月盘点").click()
            expect(summary.get_by_text("¥85,000.00")).to_be_visible()
            expect(summary.get_by_text("+¥25,000.00")).to_be_visible()
            expect(page.get_by_label("本月收入（元）")).to_have_value("0")
            expect(page.get_by_label("本月支出（元）")).to_have_value("")
            change_month(page, "2026-11")
            expect(page.get_by_label("储蓄（元）")).to_have_value("98000")
            self.assertEqual(external_requests, [])
