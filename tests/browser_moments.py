import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, choose, pick_date


class MomentLinksBrowserTest(BrowserTest):
    def test_choose_change_and_unlink_moment_from_both_modules(self):
        page = self.page
        first, second = (
            self.create("annual-goals", title=title, year=2026, completed=True) for title in ("写完短篇", "完成作品集")
        )
        self.go("/moments")
        self.button("记录重要时刻").first.click()
        form = self.dialog("记录重要时刻")
        form.get_by_role("textbox", name="时刻名称").fill("第一次发表")
        expect(form.get_by_label("发生年份")).to_have_value("2026")
        choose(form, "关联年度目标", "写完短篇")
        self.submit(form, "保存时刻")
        page.get_by_role("link", name="写完短篇", exact=True).click()
        links = self.region("重要时刻")
        links.get_by_role("link", name="第一次发表").click()
        expect(self.row("第一次发表")).to_have_attribute("aria-current", "true")

        self.go(f"/annual-plan?year=2026&goal={second}")
        self.menu(self.button("记录为重要时刻", links), "关联已有时刻")
        self.dialog("关联已有时刻").get_by_role("button", name="第一次发表").click()
        expect(links.get_by_role("link", name="第一次发表")).to_be_visible()
        page.reload()
        links.get_by_role("link", name="第一次发表").click()
        expect(page.get_by_role("link", name="完成作品集", exact=True)).to_be_visible()
        self.button("编辑「第一次发表」").click()
        form = self.dialog("编辑重要时刻")
        expect(form.get_by_role("combobox", name="关联年度目标")).to_contain_text("完成作品集")
        choose(form, "关联年度目标", "无")
        self.submit(form, "保存时刻")
        expect(page.get_by_role("link", name="完成作品集", exact=True)).to_have_count(0)

        self.go(f"/annual-plan?year=2026&goal={first}")
        self.menu(self.button("记录为重要时刻", links), "关联已有时刻")
        self.dialog("关联已有时刻").get_by_role("button", name="第一次发表").click()
        self.button("解除关联「第一次发表」").click()
        expect(links.get_by_role("link", name="第一次发表")).to_have_count(0)
        # Unlinking asks nothing and can be taken back.
        self.button("撤销").click()
        expect(links.get_by_role("link", name="第一次发表")).to_be_visible()
        self.button("解除关联「第一次发表」").click()
        expect(links.get_by_role("link", name="第一次发表")).to_have_count(0)
        page.reload()
        expect(links.get_by_text("目标完成了，可以记录为重要时刻。")).to_be_visible()

    def test_a_moment_takes_its_year_from_its_date(self):
        self.go("/moments")
        self.button("记录重要时刻").first.click()
        form = self.dialog("记录重要时刻")
        form.get_by_role("textbox", name="时刻名称").fill("第一次登台")
        pick_date(form, "具体日期", "2024-05-03")
        expect(form.get_by_label("发生年份")).to_have_count(0)
        self.submit(form, "保存时刻")
        expect(self.region("2024 年").get_by_role("listitem")).to_contain_text("2024年5月3日")


if __name__ == "__main__":
    unittest.main()
