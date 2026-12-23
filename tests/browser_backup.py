import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest
from test_backup import seed_records


class BackupBrowserTest(BrowserTest):
    def add_action(self, page, title):
        page.get_by_role("textbox", name="事项名称").fill(title)
        page.get_by_role("textbox", name="事项名称").press("Enter")
        expect(page.get_by_role("listitem").filter(has_text=title)).to_be_visible()

    def test_export_preview_cancel_restore_and_reload_open_home(self):
        page = self.page
        archive = self.directory / "export.lifeos"
        seed_records(self.database_path)
        self.go("/settings")
        with page.expect_download() as download:
            self.button("导出完整备份").click()
        self.assertEqual(download.value.suggested_filename, "LifeOS-2026-11-22.lifeos")
        download.value.save_as(archive)

        self.origin = self.serve(self.directory / "target")
        page = self.page = self.open_page("/")
        self.add_action(page, "保留至确认")
        home = page.context.new_page()
        home.goto(self.origin)
        original = home.get_by_role("listitem").filter(has_text="保留至确认")
        expect(original).to_be_visible()
        self.navigate("数据与设置")

        picker = page.locator("input[type=file]")
        picker.set_input_files({"name": "bad.lifeos", "mimeType": "application/octet-stream", "buffer": b"invalid"})
        expect(self.toast("损坏")).to_be_visible()
        expect(original).to_be_visible()

        # A valid file asks before anything is replaced.
        question = page.get_by_role("alertdialog", name="用这份备份替换当前数据？")
        picker.set_input_files(archive)
        expect(question).to_contain_text("导出时间：")
        self.button("取消", question).click()
        expect(question).to_have_count(0)
        expect(original).to_be_visible()

        picker.set_input_files(archive)
        self.button("确认替换", question).click()
        expect(self.toast("备份已恢复")).to_be_visible()
        expect(page.get_by_role("switch", name="在首页显示人生理想")).not_to_be_checked()
        expect(page.get_by_role("switch", name="在首页显示刻意练习")).to_be_checked()
        expect(home.get_by_role("checkbox", name="「慢练」已完成")).to_be_checked()
        expect(original).to_have_count(0)
        boards = home.get_by_role("region", name="板块入口")
        expect(boards.get_by_role("heading", level=3)).to_have_text(["刻意练习"])
        home.get_by_role("navigation").get_by_role("link", name="人生理想", exact=True).click()
        expect(home.get_by_role("heading", name="音乐理想", exact=True)).to_be_visible()
        home.get_by_role("navigation").get_by_role("link", name="首页总览", exact=True).click()
        self.add_action(home, "恢复后继续添加")

    def test_summary_choices_are_saved_at_once(self):
        page = self.page
        self.go("/")
        boards = self.region("板块入口")
        expect(boards.get_by_role("heading", name="人生理想")).to_be_visible()
        self.navigate("数据与设置")
        switches = [page.get_by_role("switch", name=f"在首页显示{name}") for name in ("人生理想", "财富管理")]
        for switch in switches:
            switch.click()
            expect(switch).not_to_be_checked()
        self.navigate("首页总览")
        page.reload()
        expect(boards.get_by_role("heading", name="刻意练习")).to_be_visible()
        expect(boards.get_by_role("heading", name="人生理想")).to_have_count(0)
        expect(boards.get_by_role("heading", name="财富管理")).to_have_count(0)

        # A choice that could not be saved goes back to what is stored.
        self.navigate("数据与设置")
        page.route("**/api/settings*", lambda route: route.fulfill(status=500, json={"error": "暂时无法保存"})
                   if route.request.method != "GET" else route.continue_())
        switches[0].click()
        expect(self.toast("暂时无法保存")).to_be_visible()
        expect(switches[0]).not_to_be_checked()


if __name__ == "__main__":
    unittest.main()
