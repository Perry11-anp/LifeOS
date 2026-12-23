from datetime import date
import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, choose


class WealthBrowserTest(BrowserTest):
    today = date(2026, 11, 30)

    def show_year(self, year):
        choose(self.page, "查看年份", f"{year} 年")
        expect(self.region(f"{year} 年汇总")).to_be_visible()

    def show_month(self, month):
        choose(self.page, "录入月份", f"{month}月")

    def enter(self, income=None, expenses=None):
        cash_flow = self.region("月度收支")
        for label, amount in (("收入", income), ("支出", expenses)):
            if amount is not None:
                cash_flow.get_by_label(label, exact=True).fill(amount)
        save = self.button("保存收支", cash_flow)
        save.click()
        expect(save).to_be_disabled()

    def progress(self, name, value, maximum=12):
        self.expect_progress(self.page.get_by_role("progressbar", name=name), value, maximum)

    def test_years_are_one_step_apart_and_choosing_one_keeps_the_focus(self):
        page = self.page
        self.go("/wealth")
        year = page.get_by_role("combobox", name="查看年份")
        expect(year).to_have_text("2026 年")
        self.button("上一年").click()
        expect(self.region("2025 年汇总")).to_be_visible()
        year.focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("option", name="2025 年")).to_be_focused()
        page.keyboard.press("ArrowUp")
        expect(page.get_by_role("option", name="2026 年")).to_be_focused()
        page.keyboard.press("Enter")
        expect(self.region("2026 年汇总")).to_be_visible()
        expect(year).to_be_focused()

    def test_delete_cash_flow_review_stages_and_an_item(self):
        page = self.page
        self.go("/wealth")
        self.enter("350", "120")
        expect(self.region("月度收支")).to_contain_text("结余 ¥230.00")
        for kind, name in (("资产", "储蓄"), ("负债", "贷款")):
            self.button("添加盘点项目").first.click()
            form = self.dialog("添加盘点项目")
            form.get_by_role("radio", name=kind).check()
            form.get_by_label("项目名称").fill(name)
            self.submit(form, "保存项目")
        review = self.region("月末资产负债")
        savings, loan = review.get_by_label("储蓄", exact=True), review.get_by_label("贷款", exact=True)
        savings.fill("500")
        loan.fill("100")
        self.button("确认盘点").click()
        expect(self.toast("11月盘点已确认")).to_be_visible()
        expect(review).to_contain_text("¥400.00")
        self.progress("年度盘点确认进度", 1)

        # A correction stays a draft until it is confirmed, and can be dropped.
        savings.fill("600")
        self.button("保存草稿").click()
        expect(review).to_contain_text("有待确认的更正")
        self.delete(self.button("删除盘点草稿「月末资产负债」"), "2026年11月盘点草稿")
        expect(savings).to_have_value("500")
        savings.fill("650")
        self.button("保存草稿").click()
        self.delete(self.button("删除已确认盘点「月末资产负债」"), "2026年11月盘点")
        expect(review).to_contain_text("草稿待确认")
        self.progress("年度盘点确认进度", 0)
        expect(savings).to_have_value("650")

        self.delete(self.button("删除「贷款」"), "贷款")
        expect(loan).to_have_count(0)
        self.delete(self.button("清除本月收支「月度收支」"), "2026年11月收支")
        page.reload()
        for label in ("收入", "支出"):
            expect(self.region("月度收支").get_by_label(label, exact=True)).to_have_value("")
        expect(savings).to_have_value("650")

    def test_a07_a09_a13_cash_flow_missing_zero_correction_and_complete_year(self):
        self.go("/wealth?month=2026-01")
        summary = self.region("2026 年汇总")
        self.enter("10000", "6000")
        expect(summary).to_contain_text("¥4,000.00")
        self.button("下个月").click()
        self.enter("8000", "5000")
        self.progress("年度收支录入进度", 2)
        for text in ("今年累计结余¥7,000.00", "收入 ¥18,000.00", "支出 ¥11,000.00"):
            expect(summary).to_contain_text(text)

        # Zero is an entry; a missing month is not.
        self.show_month(3)
        self.enter("0", "0")
        self.progress("年度收支录入进度", 3)
        expect(summary).to_contain_text("待补录收支：4月、5月、6月、7月、8月、9月、10月、11月、12月")
        self.show_month(2)
        self.enter(expenses="4500")
        expect(self.region("月度收支")).to_contain_text("结余 ¥3,500.00")
        expect(summary).to_contain_text("今年累计结余¥7,500.00")

        for month in range(1, 13):
            self.send("patch", "wealth-cash-flow", month=f"2027-{month:02}", income=800000, expenses=500000)
        self.button("下一年").click()
        summary = self.region("2027 年汇总")
        self.progress("年度收支录入进度", 12)
        for text in ("年度结余¥36,000.00", "收入 ¥96,000.00", "支出 ¥60,000.00"):
            expect(summary).to_contain_text(text)
        expect(summary).not_to_contain_text("待补录收支")

    def test_an_amount_that_is_not_money_is_refused_beside_it(self):
        self.go("/wealth")
        cash_flow = self.region("月度收支")
        cash_flow.get_by_label("收入", exact=True).fill("12.345")
        self.button("保存收支").click()
        expect(cash_flow.get_by_role("alert")).to_contain_text("最多两位小数")
        expect(cash_flow.get_by_label("收入", exact=True)).to_have_value("12.345")

    def test_a08_a09_home_opens_the_month_and_confirmation_updates_the_summary(self):
        page = self.page
        savings = self.create("wealth-items", name="储蓄", kind="asset")
        loan = self.create("wealth-items", name="房贷", kind="liability")
        self.send("patch", "wealth-review", month="2025-12", operation="confirm",
                  balances={str(savings): 8000000, str(loan): 2000000})
        self.go("/")
        self.row("11月").get_by_role("link").first.click()
        expect(page.get_by_role("combobox", name="录入月份")).to_have_text("11月")
        review = self.region("月末资产负债")
        review.get_by_label("储蓄", exact=True).fill("98000")
        review.get_by_label("房贷", exact=True).fill("15000")
        self.button("确认盘点").click()
        expect(self.toast("11月盘点已确认")).to_be_visible()
        self.navigate("首页总览")
        board = page.locator('[data-module="wealth"]')
        expect(board).to_contain_text("¥83,000.00")
        expect(board).to_contain_text("2026年11月")

        # Next month starts from the confirmed amounts and stays a draft until it is confirmed.
        self.navigate("财富管理")
        self.button("下个月").click()
        self.button("沿用上月已确认余额").click()
        expect(review).to_contain_text("草稿待确认")
        expect(review.get_by_label("房贷", exact=True)).to_have_value("15000")
        review.get_by_label("储蓄", exact=True).fill("100000")
        self.button("保存草稿").click()
        expect(self.toast("12月盘点草稿已保存")).to_be_visible()
        page.reload()
        expect(review.get_by_label("储蓄", exact=True)).to_have_value("100000")
        summary = self.region("2026 年汇总")
        expect(summary).to_contain_text("最近确认的净资产¥83,000.00")
        self.button("确认盘点").click()
        expect(summary).to_contain_text("年末净资产¥85,000.00")
        expect(summary).to_contain_text("+¥25,000.00")

        table = self.region("全年盘点表").last
        table.get_by_role("link", name="11月").click()
        expect(review.get_by_label("储蓄", exact=True)).to_have_value("98000")


if __name__ == "__main__":
    unittest.main()
