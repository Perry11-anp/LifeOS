from base64 import b64encode
import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest
from test_backup import seed_records


class ResetBrowserTest(BrowserTest):
    def test_reset_requires_exact_confirmation_and_preserves_exported_backup(self):
        page = self.page
        seed_records(self.database_path)
        archive = self.directory / "before-reset.lifeos"
        self.go("/settings")
        image = page.get_by_role("heading", name="数据与设置", exact=True).screenshot()
        hobby = self.create("hobbies", name="摄影")
        entry = self.send(
            "post", "hobby-entries", hobbyId=hobby, name="相册作品", kind="work", date=self.today.isoformat(),
            image={"name": "作品.png", "data": b64encode(image).decode("ascii")},
        )
        attachment = f"{self.origin}/api/attachments/{entry['attachmentId']}"
        with page.expect_download() as download:
            self.button("导出完整备份").click()
        download.value.save_as(archive)
        original_archive = archive.read_bytes()

        home = page.context.new_page()
        home.goto(self.origin)
        practice = home.get_by_role("checkbox", name="「慢练」已完成")
        expect(practice).to_be_checked()
        boards = home.get_by_role("region", name="板块入口").get_by_role("heading", level=3)
        expect(boards).to_have_text(["刻意练习"])
        self.assertEqual(page.request.get(attachment).body(), image)

        requests = []
        page.on("request", lambda request: requests.append(request) if request.url.endswith("/api/settings/reset") else None)
        start = self.region("重置所有信息").get_by_role("button", name="重置所有信息")
        form = self.dialog("重置所有信息")
        phrase = form.get_by_role("textbox", name="确认文字")
        confirm = self.button("确认重置", form)
        start.click()
        expect(form.get_by_role("alert")).to_contain_text("此操作不可撤销。")
        expect(phrase).to_be_focused()
        expect(confirm).to_be_disabled()
        phrase.fill("重置所有信")
        expect(confirm).to_be_disabled()
        self.button("取消", form).click()
        self.button("放弃").click()
        expect(form).to_have_count(0)
        expect(practice).to_be_checked()
        self.assertEqual(requests, [])
        self.assertEqual(page.request.get(attachment).body(), image)

        page.evaluate("localStorage.setItem('lifeos:journal-drafts', JSON.stringify({ '2026-11-22': {} }))")
        start.click()
        expect(phrase).to_have_value("")
        phrase.fill("重置所有信息")
        confirm.click()
        expect(self.toast("所有信息已重置")).to_be_visible()
        self.assertIsNone(page.evaluate("localStorage.getItem('lifeos:journal-drafts')"))
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].post_data_json, {"confirmation": "重置所有信息"})
        switches = self.region("首页摘要").get_by_role("switch", checked=True)
        expect(switches).to_have_count(10)
        expect(home.get_by_text("今天还没有事项", exact=True)).to_be_visible()
        expect(practice).to_have_count(0)
        expect(boards).to_have_count(10)
        self.assertEqual(page.request.get(attachment).status, 404)
        planning = page.request.get(f"{self.origin}/api/planning").json()
        self.assertEqual([planning[key] for key in ("dreams", "annualGoals", "monthGoals")], [[], [], []])
        self.assertEqual(archive.read_bytes(), original_archive)

        page.locator("input[type=file]").set_input_files(archive)
        self.button("确认替换").click()
        expect(self.toast("备份已恢复")).to_be_visible()
        expect(switches).to_have_count(1)
        expect(practice).to_be_checked()
        self.assertEqual(page.request.get(attachment).body(), image)
        home.get_by_role("navigation").get_by_role("link", name="人生理想", exact=True).click()
        expect(home.get_by_role("heading", name="音乐理想", exact=True)).to_be_visible()
        expect(home.get_by_role("region", name="关联年度目标").get_by_role("link", name="弹熟三首曲子")).to_be_visible()


if __name__ == "__main__":
    unittest.main()
