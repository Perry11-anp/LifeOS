from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from browser_backup import TODAY, navigate, profile
from e2e_support import isolated_browser, local_page, serving
from test_backup import seed_records


class ResetBrowserTest(unittest.TestCase):
    def test_reset_requires_exact_confirmation_and_preserves_exported_backup(self):
        with TemporaryDirectory() as directory, isolated_browser() as browser:
            root = Path(directory)
            server = profile(root / "isolated-profile")
            seed_records(server.database_path)
            archive = root / "before-reset.lifeos"
            with serving(server) as origin:
                page, external = local_page(browser, origin)
                page.goto(origin)
                navigate(page, "数据与设置")
                image = page.get_by_role("heading", name="数据与设置", exact=True).screenshot()
                hobby = page.request.post(f"{origin}/api/hobbies", data={"name": "摄影"})
                self.assertTrue(hobby.ok, hobby.text())
                entry = page.request.post(f"{origin}/api/hobby-entries", data={
                    "hobbyId": hobby.json()["id"],
                    "name": "相册作品",
                    "kind": "work",
                    "date": TODAY.isoformat(),
                    "image": {"name": "作品.png", "data": b64encode(image).decode("ascii")},
                })
                self.assertTrue(entry.ok, entry.text())
                attachment = f"{origin}/api/attachments/{entry.json()['attachmentId']}"
                with page.expect_download() as download:
                    page.get_by_role("button", name="导出完整备份", exact=True).click()
                download.value.save_as(archive)
                original_archive = archive.read_bytes()

                home = page.context.new_page()
                home.goto(origin)
                practice = home.get_by_role("checkbox", name="「慢练」已完成")
                expect(practice).to_be_checked()
                summaries = home.get_by_role("region", name="模块摘要")
                expect(summaries.get_by_role("heading", level=3)).to_have_text(["刻意练习"])
                self.assertEqual(page.request.get(attachment).body(), image)

                requests = []
                page.on("request", lambda request: requests.append(request) if request.url.endswith("/api/settings/reset") else None)
                section = page.get_by_role("region", name="重置所有信息")
                start = section.get_by_role("button", name="重置所有信息", exact=True)
                warning = section.get_by_text("此操作不可撤销。", exact=False)
                phrase = section.get_by_role("textbox", name="输入确认文字")
                confirm = section.get_by_role("button", name="确认重置", exact=True)
                cancel = section.get_by_role("button", name="取消重置", exact=True)
                expect(warning).to_be_hidden()
                start.click()
                expect(warning).to_be_visible()
                expect(section).to_contain_text("已导出到文件的备份可以继续使用。")
                expect(confirm).to_be_disabled()
                phrase.fill("重置所有信")
                expect(confirm).to_be_disabled()
                phrase.fill("重置所有信息 ")
                expect(confirm).to_be_disabled()
                cancel.click()
                expect(warning).to_be_hidden()
                expect(practice).to_be_checked()
                self.assertEqual(requests, [])
                self.assertEqual(page.request.get(attachment).body(), image)

                start.click()
                expect(phrase).to_have_value("")
                phrase.fill("重置所有信息")
                expect(confirm).to_be_enabled()
                confirm.click()
                expect(section.get_by_text("所有信息已重置。", exact=True)).to_be_visible()
                self.assertEqual(len(requests), 1)
                self.assertEqual(requests[0].post_data_json, {"confirmation": "重置所有信息"})
                prefs = page.get_by_role("region", name="首页摘要设置")
                expect(prefs.get_by_role("checkbox", checked=True)).to_have_count(9)
                expect(home.get_by_text("今天还没有事项。", exact=True)).to_be_visible()
                expect(practice).to_have_count(0)
                expect(summaries.get_by_role("heading", level=3)).to_have_count(9)
                self.assertEqual(page.request.get(attachment).status, 404)
                planning = page.request.get(f"{origin}/api/planning").json()
                self.assertEqual([planning[key] for key in ("dreams", "annualGoals", "monthGoals")], [[], [], []])
                self.assertEqual(archive.read_bytes(), original_archive)

                page.get_by_label("选择本地备份").set_input_files(archive)
                page.get_by_role("group", name="确认替换当前数据").get_by_role("button", name="确认替换").click()
                expect(page.get_by_text("备份已恢复。", exact=True)).to_be_visible()
                expect(prefs.get_by_role("checkbox", checked=True)).to_have_count(1)
                expect(prefs.get_by_role("checkbox", name="刻意练习", exact=True)).to_be_checked()
                expect(practice).to_be_checked()
                self.assertEqual(page.request.get(attachment).body(), image)
                navigate(home, "人生理想")
                expect(home.get_by_role("heading", name="音乐理想", exact=True)).to_be_visible()
                expect(home.get_by_role("region", name="理想详情").get_by_role("link", name="弹熟三首曲子")).to_be_visible()
                self.assertEqual(external, [])
