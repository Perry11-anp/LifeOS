import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, PHONE, pick_date


class FormDialogBrowserTest(BrowserTest):
    page_options = {"viewport": {"width": 1440, "height": 900}, "reduced_motion": "reduce"}

    def settled(self, dialog):
        # Even shortened by reduced motion, the entrance ends some frames later.
        dialog.evaluate("(element) => Promise.all(element.getAnimations().map((animation) => animation.finished))")
        return dialog.bounding_box()

    def test_a_form_asks_before_it_drops_what_was_typed(self):
        page = self.page
        self.create("dreams", title="保持阅读")
        self.go("/dreams")
        add = self.button("新建理想")
        add.click()
        form = self.dialog("新建理想")
        name = form.get_by_label("理想名称")
        expect(name).to_be_focused()
        box = self.settled(form)
        self.assertAlmostEqual(box["x"] + box["width"] / 2, 720, delta=1)
        self.assertAlmostEqual(box["y"] + box["height"] / 2, 450, delta=1)

        # Nothing typed: Escape closes at once and focus goes back to the button.
        page.keyboard.press("Escape")
        expect(form).to_have_count(0)
        expect(add).to_be_focused()

        question = page.get_by_role("alertdialog", name="放弃未保存的内容？")
        add.click()
        name.fill("财富自由")
        page.keyboard.press("Escape")
        expect(self.button("继续编辑", question)).to_be_focused()
        self.button("继续编辑", question).click()
        expect(question).to_have_count(0)
        expect(name).to_have_value("财富自由")
        # A click beside the form asks the same.
        page.mouse.click(200, 450)
        self.button("放弃", question).click()
        expect(form).to_have_count(0)
        add.click()
        expect(name).to_have_value("")

        name.fill("财富自由")
        pick_date(form, "目标日期", "2036-06-20")
        name.press("Enter")
        expect(form).to_have_count(0)
        expect(self.row("财富自由")).to_have_attribute("aria-current", "true")

        edit = self.button("编辑理想「财富自由」")
        edit.click()
        form = self.dialog("编辑理想")
        expect(form.get_by_role("button", name="目标日期")).to_have_accessible_name("目标日期 · 可选 2036年6月20日")
        page.keyboard.press("Escape")
        expect(edit).to_be_focused()
        edit.click()
        reason = form.get_by_label("为什么重要")
        reason.fill("想把时间花在自己选择的事上")
        reason.press("Control+Enter")
        expect(form).to_have_count(0)
        expect(self.region("财富自由")).to_contain_text("想把时间花在自己选择的事上")

    def test_missing_fields_and_failed_saves_are_named_in_the_form(self):
        page = self.page
        self.create("hobbies", name="摄影")
        self.go("/hobbies")
        self.button("新建爱好").click()
        form = self.dialog("新建爱好")
        name, description = form.get_by_label("爱好名称"), form.get_by_label("爱好说明")
        description.fill("周末画水彩")
        description.press("Control+Enter")
        expect(name).to_be_focused()
        expect(name).to_have_attribute("aria-invalid", "true")
        expect(form).to_contain_text("请填写")

        page.route("**/api/hobbies", lambda route: (
            route.fulfill(status=500, json={"error": "资料库暂时无法写入。"}) if route.request.method == "POST" else route.continue_()
        ))
        name.fill("绘画")
        expect(name).not_to_have_attribute("aria-invalid", "true")
        description.press("Control+Enter")
        expect(page.get_by_role("alert")).to_have_text("资料库暂时无法写入。")
        expect(description).to_have_value("周末画水彩")
        page.unroute("**/api/hobbies")
        self.submit(form, "保存爱好")
        expect(self.region("绘画")).to_contain_text("周末画水彩")

    def test_going_back_closes_what_is_open_before_it_leaves(self):
        page = self.page
        first = self.create("dreams", title="财富自由")
        self.create("dreams", title="去50个不同国家旅游")
        self.go(f"/dreams?dream={first}")
        self.region("理想清单").get_by_role("link", name="去50个不同国家旅游").click()
        self.button("编辑理想「去50个不同国家旅游」").click()
        form = self.dialog("编辑理想")
        form.get_by_label("理想名称").fill("去60个不同国家旅游")

        # The button of the browser, and the one of Android, which asks the page through this function.
        question = page.get_by_role("alertdialog", name="放弃未保存的内容？")
        page.go_back()
        self.button("继续编辑", question).click()
        expect(question).to_have_count(0)
        self.assertTrue(page.evaluate("window.lifeosBack()"))
        self.button("放弃", question).click()
        expect(form).to_have_count(0)
        expect(self.region("去50个不同国家旅游")).to_be_visible()
        self.assertFalse(page.evaluate("window.lifeosBack()"))
        page.go_back()
        expect(self.region("财富自由")).to_be_visible()

        # A menu closes the same way.
        self.go(f"/dreams?dream={first}")
        self.button("新建", page.get_by_role("banner")).click()
        expect(page.get_by_role("menu")).to_be_visible()
        self.assertTrue(page.evaluate("window.lifeosBack()"))
        expect(page.get_by_role("menu")).to_have_count(0)

    def test_turning_the_phone_keeps_the_form_as_it_is(self):
        page = self.page = self.open_page("/dreams", reduced_motion="reduce", **PHONE)
        portrait, landscape = PHONE["viewport"], {"width": 844, "height": 390}
        self.button("新建理想").click()
        form = self.dialog("新建理想")
        # Wider than a phone it is the dialog of the desktop, with other buttons. That alone is not a change.
        page.set_viewport_size(landscape)
        expect(self.button("保存理想", form)).to_have_text("保存理想")
        page.keyboard.press("Escape")
        expect(form).to_have_count(0)

        self.button("新建理想").click()
        form.get_by_label("理想名称").fill("财富自由")
        page.set_viewport_size(portrait)
        expect(self.button("保存理想", form)).to_have_text("保存")
        expect(form.get_by_label("理想名称")).to_have_value("财富自由")
        self.assertEqual(page.evaluate("document.body.getBoundingClientRect().width"), portrait["width"])
        page.keyboard.press("Escape")
        self.button("放弃", page.get_by_role("alertdialog", name="放弃未保存的内容？")).click()
        expect(form).to_have_count(0)

    def test_the_phone_sheet_rises_from_the_bottom_with_its_actions_on_top(self):
        page = self.page = self.open_page("/dreams", reduced_motion="reduce", **PHONE)
        self.button("新建理想").click()
        sheet = self.dialog("新建理想")
        cancel, save = self.button("取消", sheet), self.button("保存理想", sheet)
        expect(save).to_have_text("保存")
        self.settled(sheet)
        box = {name: item.bounding_box() for name, item in (
            ("sheet", sheet), ("cancel", cancel), ("title", sheet.get_by_role("heading")), ("save", save), ("field", sheet.get_by_label("理想名称")),
        )}
        self.assertEqual((box["sheet"]["x"], box["sheet"]["width"]), (0, 390))
        # Its last 48px hang below the screen, for a drag upwards.
        self.assertEqual(box["sheet"]["y"] + box["sheet"]["height"], 844 + 48)
        self.assertLess(box["cancel"]["x"] + box["cancel"]["width"], box["title"]["x"])
        self.assertGreater(box["save"]["x"], box["title"]["x"] + box["title"]["width"])
        self.assertLess(box["save"]["y"] + box["save"]["height"], box["field"]["y"])
        self.assertGreaterEqual(box["save"]["height"], 48)
        self.assertGreaterEqual(box["cancel"]["height"], 48)
        sheet.get_by_label("理想名称").fill("学会弹钢琴")
        save.tap()
        expect(sheet).to_have_count(0)
        expect(self.region("学会弹钢琴")).to_be_visible()

    def test_every_page_opens_its_new_record_form_and_gives_the_focus_back(self):
        page = self.page
        for path, label, field in (
            ("moments", "记录重要时刻", "时刻名称"),
            ("journal", "写成功日记", "今日核心感受"),
            ("hobbies", "新建爱好", "爱好名称"),
            ("learning", "新建学习方向", "方向名称"),
            ("health", "安排运动", "运动项目"),
            ("health", "记录健康数据", "体重（公斤）"),
            ("career", "新建项目", "项目名称"),
            ("career", "新建联系人", "联系人姓名"),
            ("annual-plan", "新建年度目标", "年度目标名称"),
            ("practice", "新增技能", "技能名称"),
            ("wealth", "添加盘点项目", "项目名称"),
        ):
            with self.subTest(label):
                self.go(f"/{path}")
                add = self.button(label).first
                add.click()
                form = self.dialog(label)
                expect(form.get_by_label(field)).to_be_focused()
                page.keyboard.press("Escape")
                expect(form).to_have_count(0)
                expect(add).to_be_focused()

    def test_ticking_a_practice_or_an_exercise_asks_over_its_row(self):
        page = self.page
        day = str(self.today)
        skill = self.create("skills", name="指弹")
        self.create("actions", kind="practice", title="练习音阶", date=day, skillId=skill)
        self.create("health-schedules", name="晨跑", startsOn=day, intervalDays=1)
        self.go("/")
        for name, title, minutes in (("练习音阶", "完成练习", "练习时长（分钟）"), ("晨跑", "完成运动", "运动时长（分钟）")):
            with self.subTest(name):
                checkbox = page.get_by_role("checkbox", name=f"为「{name}」标记完成")
                checkbox.click()
                form = self.dialog(title)
                expect(form.get_by_text(name, exact=True)).to_be_visible()
                expect(form.get_by_label(minutes)).to_be_focused()
                page.keyboard.press("Escape")
                expect(form).to_have_count(0)
                expect(checkbox).to_be_focused()
                expect(checkbox).not_to_be_checked()


if __name__ == "__main__":
    unittest.main()
