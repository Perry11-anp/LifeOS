from base64 import b64encode
import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, choose


class LibraryBrowserTest(BrowserTest):
    def test_deletions_in_library_and_moments_leave_other_records_alone(self):
        page = self.page
        day = str(self.today)
        direction = self.create("learning-directions", name="色彩学")
        resource = self.create("learning-resources", directionId=direction, name="色彩辞典", kind="book", status="active")
        hobby = self.create("hobbies", name="绘画")
        moment = self.create("moments", title="第一次参展", year=self.today.year)
        self.go("/")
        picture = page.get_by_role("heading", name="今日计划").screenshot()
        self.create("hobby-entries", hobbyId=hobby, name="窗边", kind="work", date=day,
                    image={"name": "作品.png", "data": b64encode(picture).decode("ascii")})

        # Deleting a resource leads back to its direction.
        self.go(f"/learning?resource={resource}")
        self.delete(self.button("删除「色彩辞典」"), "色彩辞典")
        expect(self.region("色彩学")).to_contain_text("此方向还没有学习资料")
        self.delete(self.button("删除「色彩学」"), "色彩学")
        expect(page.get_by_text("还没有学习方向", exact=True)).to_be_visible()

        # A picture can go without its record.
        self.go(f"/hobbies?hobby={hobby}")
        image = page.get_by_role("img", name="窗边")
        expect(image).to_be_visible()
        more = self.button("「窗边」的更多操作")
        menu = self.row("窗边").get_by_role("group").get_by_role("button")
        expect(menu.or_(more).first).to_be_attached()
        self.button("删除作品图片「窗边」").click()
        question = self.dialog("删除「窗边的作品图片」？")
        expect(question).to_contain_text("活动或作品记录会保留。")
        self.button("取消", question).click()
        expect(image).to_be_visible()
        self.delete(self.button("删除作品图片「窗边」"), "窗边的作品图片")
        expect(image).to_have_count(0)
        self.delete(self.button("删除「窗边」"), "窗边")
        expect(self.row("窗边")).to_have_count(0)
        self.delete(self.button("删除「绘画」"), "绘画")
        expect(page.get_by_text("还没有爱好", exact=True)).to_be_visible()

        self.go(f"/moments?moment={moment}")
        expect(self.row("第一次参展")).to_be_focused()
        self.delete(self.button("删除「第一次参展」"), "第一次参展")
        page.reload()
        expect(page.get_by_text("还没有重要时刻", exact=True)).to_be_visible()

    def test_resources_and_entries_change_parent_from_either_side(self):
        page = self.page
        colour = self.create("learning-directions", name="色彩学")
        design = self.create("learning-directions", name="视觉设计")
        self.create("learning-resources", directionId=colour, name="色彩辞典", kind="book", status="active")
        self.go(f"/learning?direction={design}")
        self.menu(self.button("添加资料"), "从其他方向移入")
        self.dialog("从其他方向移入").get_by_role("button", name="色彩辞典").click()
        self.region("视觉设计").get_by_role("link", name="色彩辞典").click()
        self.button("编辑资料「色彩辞典」").click()
        form = self.dialog("编辑资料")
        choose(form, "所属学习方向", "色彩学")
        self.submit(form, "保存资料")
        page.get_by_role("link", name="色彩学", exact=True).last.click()
        page.reload()
        expect(self.region("色彩学").get_by_role("link", name="色彩辞典")).to_be_visible()

        painting = self.create("hobbies", name="绘画")
        watercolour = self.create("hobbies", name="水彩")
        self.create("hobby-entries", hobbyId=painting, name="窗边", kind="work", date=str(self.today))
        self.go(f"/hobbies?hobby={watercolour}")
        self.menu(self.button("添加活动或作品"), "从其他爱好移入")
        self.dialog("从其他爱好移入").get_by_role("button", name="窗边").click()
        expect(self.row("窗边")).to_be_visible()
        self.button("编辑记录「窗边」").click()
        form = self.dialog("编辑记录")
        choose(form, "所属爱好", "绘画")
        self.submit(form, "保存记录")
        expect(self.region("绘画")).to_be_visible()
        page.reload()
        expect(self.row("窗边")).to_be_visible()

    def test_a06_and_a11_notes_artwork_timeline_and_restore(self):
        page = self.page
        archive, picture = self.directory / "test.lifeos", self.directory / "窗边画作.png"
        self.go("/")
        page.get_by_role("heading", name="今日计划").screenshot(path=picture)

        self.navigate("终身学习")
        self.button("新建学习方向").click()
        form = self.dialog("新建学习方向")
        form.get_by_label("方向名称").fill("色彩研究")
        self.submit(form, "保存学习方向")
        self.button("新建资料").first.click()
        form = self.dialog("新建资料")
        form.get_by_label("资料名称").fill("色彩笔记")
        form.get_by_role("radio", name="在学").check()
        form.get_by_label("学习笔记").fill("留意冷暖变化")
        self.submit(form, "保存资料")
        direction = self.region("色彩研究")
        progress = page.get_by_role("progressbar", name="本方向学习资料完成进度")
        self.expect_progress(progress, 0, 1)
        direction.get_by_role("region", name="在学").get_by_role("link", name="色彩笔记").click()
        expect(page.get_by_text("留意冷暖变化")).to_be_visible()

        # The state changes in place; the way back shows it among what is learned.
        self.region("色彩笔记").get_by_role("radio", name="已学完").check()
        actions = page.get_by_role("progressbar", name="行动完成进度")
        self.menu(self.button("添加行动"), "安排学习行动")
        form = self.dialog("安排学习行动")
        form.get_by_label("事项名称").fill("对比两种颜色")
        self.submit(form, "保存事项")
        self.expect_progress(actions, 0, 1)
        page.get_by_role("checkbox", name="为「对比两种颜色」标记完成").click()
        self.expect_progress(actions, 1, 1)
        page.get_by_role("link", name="色彩研究", exact=True).last.click()
        expect(direction.get_by_role("region", name="已学完").get_by_role("link", name="色彩笔记")).to_be_visible()
        self.expect_progress(progress, 1, 1)

        self.navigate("兴趣爱好")
        for index, (hobby, entry, kind, label, value) in enumerate((
            ("绘画", "窗边", "收藏作品", None, None),
            ("电影", "周末观影", "记录活动", "评分", "8"),
            ("旅行", "沿河散步", "记录活动", "地点", "老城区"),
        )):
            self.button("新建爱好").click()
            form = self.dialog("新建爱好")
            form.get_by_label("爱好名称").fill(hobby)
            self.submit(form, "保存爱好")
            expect(self.region(hobby)).to_be_visible()
            self.menu(self.button("添加活动或作品"), kind)
            form = self.dialog("添加活动或作品")
            expect(form.get_by_role("radio", name="作品" if kind == "收藏作品" else "活动")).to_be_checked()
            form.get_by_label("活动或作品名称").fill(entry)
            if label:
                form.get_by_label(label).fill(value)
            else:
                form.locator("input[type=file]").set_input_files(picture)
            self.submit(form, "保存记录")
            expect(self.row(entry)).to_be_visible()
        expect(self.row("沿河散步")).to_contain_text("老城区")
        page.get_by_role("link", name="电影", exact=True).click()
        expect(self.row("周末观影")).to_contain_text("8/10 分")
        page.get_by_role("link", name="绘画", exact=True).click()
        image = page.get_by_role("img", name="窗边")
        expect(image).to_have_js_property("complete", True)
        self.assertGreater(image.evaluate("(image) => image.naturalWidth"), 0)
        self.menu(self.button("添加行动"), "安排下次活动")
        form = self.dialog("安排下次活动")
        form.get_by_label("事项名称").fill("练习调色")
        self.submit(form, "保存事项")
        page.get_by_role("checkbox", name="为「练习调色」标记完成").click()
        self.expect_progress(actions, 1, 1)

        goal = self.create("annual-goals", title="完成第一张画", year=self.today.year, completed=True)
        self.go(f"/annual-plan?year={self.today.year}&goal={goal}")
        self.button("记录为重要时刻").click()
        form = self.dialog("记录重要时刻")
        expect(form.get_by_label("时刻名称")).to_have_value("完成第一张画")
        form.get_by_label("意义").fill("完成了第一次完整练习")
        self.submit(form, "保存时刻")
        expect(self.row("完成第一张画").get_by_role("link", name="完成第一张画")).to_be_visible()
        self.button("记录重要时刻").click()
        form = self.dialog("记录重要时刻")
        form.get_by_label("时刻名称").fill("第一次看画展")
        form.get_by_label("发生年份").fill("2012")
        self.submit(form, "保存时刻")
        choose(page, "筛选年份", "2012 年")
        expect(self.region("2012 年")).to_contain_text("只记得年份")
        expect(self.row("完成第一张画")).to_have_count(0)

        self.navigate("首页总览")
        expect(self.row("对比两种颜色")).to_have_count(1)
        self.navigate("数据与设置")
        with page.expect_download() as download:
            self.button("导出完整备份").click()
        download.value.save_as(archive)

        # The same records, pictures included, in an empty LifeOS.
        self.origin = self.serve(self.directory / "empty")
        page = self.page = self.open_page("/settings")
        page.locator("input[type=file]").set_input_files(archive)
        self.button("确认替换").click()
        expect(self.toast("备份已恢复")).to_be_visible()
        self.navigate("兴趣爱好")
        page.get_by_role("link", name="绘画", exact=True).click()
        image = page.get_by_role("img", name="窗边")
        expect(image).to_be_visible()
        response = page.request.get(f"{self.origin}{image.get_attribute('src')}")
        self.assertEqual(response.body(), picture.read_bytes())
        self.navigate("终身学习")
        self.region("色彩研究").get_by_role("link", name="色彩笔记").click()
        self.button("编辑资料「色彩笔记」").click()
        form = self.dialog("编辑资料")
        expect(form.get_by_label("学习笔记")).to_have_value("留意冷暖变化")
        form.get_by_label("学习笔记").fill("继续记录冷暖变化")
        self.submit(form, "保存资料")
        expect(page.get_by_text("继续记录冷暖变化")).to_be_visible()
        self.navigate("重要时刻")
        self.row("完成第一张画").get_by_role("link", name="完成第一张画").click()
        expect(self.region("完成第一张画")).to_be_visible()


if __name__ == "__main__":
    unittest.main()
