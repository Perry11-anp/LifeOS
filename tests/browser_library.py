from base64 import b64encode
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)


def navigate(page, label):
    page.get_by_role("navigation").get_by_role("link", name=label, exact=True).click()


class LibraryBrowserTest(unittest.TestCase):
    def profile(self, path):
        return create_server("127.0.0.1", 0, data_dir=path, static_dir=STATIC, today=lambda: TODAY)

    def test_library_and_moments_deletions_preserve_independent_records(self):
        with TemporaryDirectory() as directory, serving(self.profile(Path(directory))) as origin, isolated_browser() as browser:
            page, _ = local_page(browser, origin)

            def create(endpoint, values):
                response = page.request.post(f"{origin}/api/{endpoint}", data=values)
                self.assertTrue(response.ok, response.text())
                return response.json()["id"]

            def confirm(label):
                page.get_by_role("button", name=label, exact=True).click()
                page.get_by_role("alertdialog").get_by_role("button", name="确认删除").click()

            direction = create("learning-directions", {"name": "色彩学"})
            resource = create("learning-resources", {"directionId": direction, "name": "色彩辞典", "kind": "book", "status": "active"})
            hobby = create("hobbies", {"name": "绘画"})
            moment = create("moments", {"title": "第一次参展", "year": TODAY.year})
            page.goto(origin)
            picture = page.get_by_role("heading", name="今日计划").screenshot()
            create("hobby-entries", {
                "hobbyId": hobby, "name": "窗边", "kind": "work", "date": TODAY.isoformat(),
                "image": {"name": "作品.png", "data": b64encode(picture).decode("ascii")},
            })

            page.goto(f"{origin}/#/learning?resource={resource}")
            confirm("删除学习资料")
            expect(page.get_by_role("heading", name="色彩学", exact=True)).to_be_visible()
            expect(page.get_by_role("link", name="色彩辞典")).to_have_count(0)
            confirm("删除学习方向")
            expect(page.get_by_role("link", name="色彩学", exact=True)).to_have_count(0)

            page.goto(f"{origin}/#/hobbies?hobby={hobby}")
            expect(page.get_by_role("img", name="窗边")).to_be_visible()
            page.get_by_role("button", name="删除作品图片").click()
            page.get_by_role("alertdialog").get_by_role("button", name="取消删除").click()
            expect(page.get_by_role("img", name="窗边")).to_be_visible()
            page.get_by_role("button", name="编辑记录").click()
            editor = page.get_by_role("dialog", name="编辑活动或作品")
            notes = editor.get_by_role("textbox", name="记录与感受")
            notes.fill("还在编辑的笔记")
            editor.get_by_role("button", name="删除作品图片", exact=True).click()
            page.get_by_role("alertdialog").get_by_role("button", name="确认删除").click()
            expect(page.get_by_role("img", name="窗边")).to_have_count(0)
            expect(notes).to_have_value("还在编辑的笔记")
            editor.get_by_role("button", name="取消", exact=True).click()
            editor.get_by_role("button", name="放弃", exact=True).click()
            expect(editor).to_have_count(0)
            expect(page.get_by_role("heading", name="窗边", exact=True)).to_be_visible()
            confirm("删除爱好记录")
            expect(page.get_by_role("heading", name="窗边", exact=True)).to_have_count(0)
            confirm("删除爱好")
            expect(page.get_by_role("link", name="绘画", exact=True)).to_have_count(0)

            page.goto(f"{origin}/#/moments?moment={moment}")
            expect(page.get_by_role("heading", name="第一次参展", exact=True)).to_be_visible()
            confirm("删除重要时刻")
            expect(page.get_by_role("heading", name="第一次参展", exact=True)).to_have_count(0)
            page.reload()
            expect(page.get_by_text("暂无重要时刻。", exact=True)).to_be_visible()

    def test_resources_and_hobby_entries_can_change_parent_from_either_form(self):
        with TemporaryDirectory() as directory, serving(self.profile(Path(directory))) as origin, isolated_browser() as browser:
            page, _ = local_page(browser, origin)

            def create(endpoint, values):
                response = page.request.post(f"{origin}/api/{endpoint}", data=values)
                self.assertTrue(response.ok, response.text())
                return response.json()["id"]

            original = create("learning-directions", {"name": "色彩学"})
            destination = create("learning-directions", {"name": "视觉设计"})
            create("learning-resources", {"directionId": original, "name": "色彩辞典", "kind": "book", "status": "active"})
            page.goto(f"{origin}/#/learning?direction={destination}")
            page.get_by_label("其他方向的资料").select_option(label="色彩辞典 · 色彩学")
            page.get_by_role("button", name="移入现有资料").click()
            expect(page.get_by_role("heading", name="色彩辞典", exact=True)).to_be_visible()
            page.get_by_role("button", name="编辑资料").click()
            page.get_by_label("所属学习方向").select_option(label="色彩学")
            page.get_by_role("button", name="保存资料").click()
            expect(page.get_by_role("heading", name="色彩学", exact=True)).to_be_visible()
            page.reload()
            expect(page.get_by_role("heading", name="色彩辞典", exact=True)).to_be_visible()

            original = create("hobbies", {"name": "绘画"})
            destination = create("hobbies", {"name": "水彩"})
            create("hobby-entries", {"hobbyId": original, "name": "窗边", "kind": "work", "date": TODAY.isoformat()})
            page.goto(f"{origin}/#/hobbies?hobby={destination}")
            page.get_by_label("其他爱好的活动或作品").select_option(label="窗边 · 绘画")
            page.get_by_role("button", name="移入现有活动或作品").click()
            expect(page.get_by_role("heading", name="窗边", exact=True)).to_be_visible()
            page.get_by_role("button", name="编辑记录").click()
            page.get_by_label("所属爱好").select_option(label="绘画")
            page.get_by_role("button", name="保存活动或作品").click()
            expect(page.get_by_role("heading", name="绘画", exact=True)).to_be_visible()
            page.reload()
            expect(page.get_by_role("heading", name="窗边", exact=True)).to_be_visible()

    def test_a06_and_a11_notes_artwork_timeline_and_restore(self):
        with TemporaryDirectory() as directory, isolated_browser() as browser:
            root = Path(directory)
            archive = root / "test.lifeos"
            picture = root / "窗边画作.png"
            with serving(self.profile(root / "source")) as origin:
                page, external = local_page(browser, origin)
                page.goto(origin)
                page.get_by_role("heading", name="今日计划").screenshot(path=picture)
                navigate(page, "终身学习")
                page.get_by_role("button", name="新建学习方向").click()
                page.get_by_label("方向名称").fill("色彩研究")
                page.get_by_role("button", name="保存学习方向").click()
                page.get_by_role("button", name="添加资料").click()
                page.get_by_label("资料名称").fill("色彩笔记")
                page.get_by_label("学习状态").select_option("active")
                page.get_by_label("学习笔记").fill("留意冷暖变化")
                page.get_by_role("button", name="保存资料").click()
                expect(page.get_by_text("留意冷暖变化")).to_be_visible()
                learning_board = page.get_by_role("group", name="学习资料看板")
                expect(learning_board.get_by_role("region", name="在学").get_by_role("link", name="色彩笔记")).to_be_visible()
                resource_progress = page.get_by_role("progressbar", name="本方向学习资料完成进度")
                expect(resource_progress).to_have_attribute("max", "1")
                expect(resource_progress).to_have_attribute("value", "0")
                page.get_by_role("button", name="编辑资料").click()
                page.get_by_label("学习状态").select_option("completed")
                page.get_by_role("button", name="保存资料").click()
                expect(learning_board.get_by_role("region", name="已学完").get_by_role("link", name="色彩笔记")).to_be_visible()
                expect(resource_progress).to_have_attribute("value", "1")
                page.get_by_role("button", name="安排学习行动").click()
                page.get_by_label("行动名称").fill("对比两种颜色")
                page.get_by_role("button", name="保存行动").click()
                expect(page.get_by_text("对比两种颜色")).to_be_visible()
                action_progress = page.get_by_role("progressbar", name="行动完成进度")
                expect(action_progress).to_have_attribute("max", "1")
                expect(action_progress).to_have_attribute("value", "0")
                page.get_by_role("checkbox", name="为「对比两种颜色」标记完成").click()
                expect(action_progress).to_have_attribute("value", "1")

                navigate(page, "兴趣爱好")
                page.get_by_role("button", name="新建爱好").click()
                page.get_by_label("爱好名称").fill("绘画")
                page.get_by_role("button", name="保存爱好").click()
                page.get_by_role("button", name="添加活动或作品").click()
                page.get_by_label("活动或作品名称").fill("窗边")
                page.get_by_label("记录类型", exact=True).select_option("work")
                page.get_by_label("作品图片").set_input_files(picture)
                page.get_by_role("button", name="保存活动或作品").click()
                hobby_board = page.get_by_role("group", name="活动与作品看板")
                image = hobby_board.get_by_role("region", name="作品").get_by_role("img", name="窗边")
                expect(image).to_be_visible()
                expect(image).to_have_js_property("complete", True)
                self.assertGreater(image.evaluate("(image) => image.naturalWidth"), 0)
                expect(page.get_by_text("还没有安排的行动。", exact=True)).to_be_visible()
                expect(action_progress).to_have_attribute("value", "0")
                page.get_by_role("button", name="安排下次活动").click()
                page.get_by_label("行动名称").fill("练习调色")
                page.get_by_role("button", name="保存行动").click()
                expect(action_progress).to_have_attribute("max", "1")
                expect(action_progress).to_have_attribute("value", "0")
                page.get_by_role("checkbox", name="为「练习调色」标记完成").click()
                expect(action_progress).to_have_attribute("value", "1")
                for hobby, activity, label, value in (
                    ("电影", "周末观影", "评分（1 至 10 分）", "8"),
                    ("旅行", "沿河散步", "地点", "老城区"),
                ):
                    page.get_by_role("button", name="新建爱好").click()
                    page.get_by_label("爱好名称").fill(hobby)
                    page.get_by_role("button", name="保存爱好").click()
                    expect(page.get_by_role("heading", name=hobby, exact=True)).to_be_visible()
                    page.get_by_role("button", name="添加活动或作品").click()
                    page.get_by_label("活动或作品名称").fill(activity)
                    page.get_by_label(label, exact=True).fill(value)
                    page.get_by_role("button", name="保存活动或作品").click()
                    expect(hobby_board.get_by_role("region", name="活动").get_by_role("heading", name=activity)).to_be_visible()
                expect(page.get_by_text("老城区")).to_be_visible()
                page.get_by_role("link", name="电影", exact=True).click()
                expect(page.get_by_text("8/10 分")).to_be_visible()

                goal = page.request.post(
                    f"{origin}/api/annual-goals", data={"title": "完成第一张画", "year": TODAY.year, "completed": True},
                ).json()
                page.goto(f"{origin}/#/annual-plan?year={TODAY.year}&goal={goal['id']}")
                page.get_by_role("link", name="记录为重要时刻").click()
                expect(page.get_by_label("时刻名称")).to_have_value("完成第一张画")
                page.get_by_label("意义").fill("完成了第一次完整练习")
                page.get_by_role("button", name="保存时刻").click()
                expect(page.get_by_role("link", name="查看年度目标 · 完成第一张画")).to_be_visible()
                page.get_by_role("button", name="记录重要时刻").click()
                page.get_by_label("时刻名称").fill("第一次看画展")
                page.get_by_label("发生年份").fill("2012")
                page.get_by_role("button", name="保存时刻").click()
                page.get_by_label("筛选年份").select_option("2012")
                moments_board = page.get_by_role("group", name="重要时刻看板")
                expect(moments_board.get_by_role("region", name="2012 年").get_by_text("只记得 2012 年")).to_be_visible()
                expect(page.get_by_role("heading", name="完成第一张画")).to_have_count(0)

                navigate(page, "首页总览")
                expect(page.get_by_role("listitem").filter(has_text="对比两种颜色")).to_have_count(1)
                expect(page.get_by_text("第一次看画展", exact=True)).to_have_count(0)
                navigate(page, "数据与设置")
                with page.expect_download() as download:
                    page.get_by_role("button", name="导出完整备份").click()
                download.value.save_as(archive)
                self.assertEqual(external, [])

            with serving(self.profile(root / "empty")) as origin:
                page, external = local_page(browser, origin)
                page.goto(origin)
                navigate(page, "数据与设置")
                page.get_by_label("选择本地备份").set_input_files(archive)
                page.get_by_role("button", name="确认替换").click()
                expect(page.get_by_text("备份已恢复。")).to_be_visible()
                navigate(page, "兴趣爱好")
                page.get_by_role("link", name="绘画").click()
                image = page.get_by_role("img", name="窗边")
                expect(image).to_be_visible()
                expect(page.get_by_role("progressbar", name="行动完成进度")).to_have_attribute("value", "1")
                response = page.request.get(f"{origin}{image.get_attribute('src')}")
                self.assertEqual(response.body(), picture.read_bytes())
                navigate(page, "终身学习")
                expect(page.get_by_role("progressbar", name="全部学习资料完成进度")).to_have_attribute("value", "1")
                page.get_by_role("link", name="色彩研究").click()
                page.get_by_role("link", name="色彩笔记").click()
                expect(page.get_by_text("留意冷暖变化")).to_be_visible()
                page.get_by_role("button", name="编辑资料").click()
                page.get_by_label("学习笔记").fill("继续记录冷暖变化")
                page.get_by_role("button", name="保存资料").click()
                expect(page.get_by_text("继续记录冷暖变化")).to_be_visible()
                navigate(page, "重要时刻")
                page.get_by_role("link", name="查看年度目标 · 完成第一张画").click()
                expect(page.get_by_role("heading", name="完成第一张画", exact=True)).to_be_visible()
                self.assertEqual(external, [])
