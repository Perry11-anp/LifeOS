import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, PHONE, choose, pick_date


TODAY, YESTERDAY = "2026-11-22", "2026-11-21"
TODAY_TITLE = "2026年11月22日星期日"


class JournalBrowserTest(BrowserTest):
    page_options = {"viewport": {"width": 1440, "height": 900}, "reduced_motion": "reduce"}

    def write(self, **fields):
        """Fills in the open form, by the label of each field."""
        form = self.dialog("写成功日记")
        for label, text in fields.items():
            form.get_by_label(label).fill(text)
        return form

    def entries(self):
        return self.page.request.get(f"{self.origin}/api/journal").json()["entries"]

    def expect_no_draft(self):
        """A draft goes once the save behind the page is done."""
        self.page.wait_for_function("() => localStorage.getItem('lifeos:journal-drafts') === null")

    def test_an_entry_is_written_read_added_to_and_deleted(self):
        page = self.page
        self.go("/journal")
        self.button("写成功日记").click()
        form = self.dialog("写成功日记")
        expect(form.get_by_label("今日核心感受")).to_be_focused()
        expect(self.button("保存日记", form)).to_be_disabled()
        self.write(今日核心感受="踏实", 今日的成功小事="写完总结\n跑了三公里", 其他="回家路上看到晚霞")
        self.submit(form, "保存日记")
        entry = self.region(TODAY_TITLE)
        expect(entry).to_contain_text("写完总结\n跑了三公里", use_inner_text=True)
        expect(entry).not_to_contain_text("明日小期待")
        expect(page).to_have_url(f"{self.origin}/#/journal?entry=1")

        self.button("编辑「11月22日的日记」").click()
        form = self.dialog("编辑成功日记")
        form.get_by_label("明日小期待").fill("早点睡")
        self.submit(form, "保存日记")
        expect(entry).to_contain_text("早点睡")
        page.reload()
        expect(entry).to_contain_text("回家路上看到晚霞")
        self.assertEqual(len(self.entries()), 1)
        self.expect_no_draft()

        self.delete(self.button("删除「11月22日的日记」"), "11月22日的日记")
        expect(page.get_by_text("还没有日记", exact=True)).to_be_visible()
        self.assertEqual(self.entries(), [])

    def test_what_was_done_that_day_is_brought_in_once(self):
        for title, day, done in (("整理书桌", TODAY, False), ("给妈妈打电话", TODAY, True), ("还书", YESTERDAY, True)):
            self.send("patch", f"actions/{self.create('actions', title=title)}", date=day, completed=done)
        schedule = self.create("health-schedules", name="晨跑", startsOn=TODAY, intervalDays=0)
        self.send("patch", "health-occurrence", scheduleId=schedule, originalDate=TODAY, performedOn=TODAY, minutes=30)
        self.go("/journal")
        self.button("写成功日记").click()
        form = self.write(今日的成功小事="早起")
        wins, bring = form.get_by_label("今日的成功小事"), self.button("带入当天完成的事项", form)
        bring.click()
        expect(wins).to_have_value("早起\n给妈妈打电话\n晨跑")
        bring.click()
        expect(self.toast("当天完成的事项都已写在里面。")).to_be_visible()
        expect(wins).to_have_value("早起\n给妈妈打电话\n晨跑")
        pick_date(form, "日期", YESTERDAY)
        bring.click()
        expect(wins).to_have_value("早起\n给妈妈打电话\n晨跑\n还书")
        pick_date(form, "日期", "2026-11-20")
        bring.click()
        expect(self.toast("这一天还没有打勾的事项。")).to_be_visible()

    def test_the_hope_of_the_day_before_stands_above_the_form(self):
        self.create("journal-entries", date=YESTERDAY, hope="慢慢吃一顿早饭")
        self.go("/journal")
        self.button("写今天的日记").click()
        form = self.dialog("写成功日记")
        expect(form).to_contain_text("前一天的小期待")
        expect(form).to_contain_text("慢慢吃一顿早饭")
        pick_date(form, "日期", "2026-11-20")
        expect(form).not_to_contain_text("前一天的小期待")

    def test_unsaved_text_survives_a_reload_until_it_is_saved_or_given_up(self):
        page = self.page
        self.create("journal-entries", date="2026-11-20", feeling="轻松")
        self.go("/journal")
        self.button("写今天的日记").click()
        self.write(今日核心感受="平静", 其他="写到一半")
        page.reload()
        unfinished = self.region("没写完的日记")
        expect(unfinished).to_contain_text(TODAY_TITLE)
        self.button("继续写", unfinished).click()
        form = self.dialog("写成功日记")
        expect(form.get_by_label("其他")).to_have_value("写到一半")

        # Closing it untouched leaves the draft; giving up a change drops it.
        page.keyboard.press("Escape")
        expect(form).to_have_count(0)
        expect(unfinished).to_be_visible()
        self.button("继续写", unfinished).click()
        form.get_by_label("其他").fill("写到一半，又写了一点")
        page.keyboard.press("Escape")
        self.button("放弃").click()
        expect(form).to_have_count(0)
        expect(unfinished).to_have_count(0)
        self.expect_no_draft()

        self.button("写今天的日记").click()
        self.write(今日核心感受="平静")
        page.reload()
        self.delete(self.button("删除「11月22日没写完的日记」"), "11月22日没写完的日记")
        expect(unfinished).to_have_count(0)

        self.button("写今天的日记").click()
        self.write(今日核心感受="平静")
        page.reload()
        self.button("继续写", unfinished).click()
        self.submit(form, "保存日记")
        expect(self.region(TODAY_TITLE)).to_contain_text("平静")
        expect(unfinished).to_have_count(0)
        self.expect_no_draft()

    def test_a_failed_save_loses_nothing(self):
        page = self.page
        page.route("**/api/journal-entries", lambda route: route.fulfill(status=500, json={"error": "资料库暂时无法写入。"}))
        self.go("/journal")
        self.button("写成功日记").click()
        form = self.write(其他="很长的心事")
        self.button("保存日记", form).click()
        expect(form.get_by_role("alert")).to_have_text("资料库暂时无法写入。")
        expect(form.get_by_label("其他")).to_have_value("很长的心事")
        page.reload()
        self.button("继续写").click()
        expect(form.get_by_label("其他")).to_have_value("很长的心事")
        page.unroute("**/api/journal-entries")
        self.submit(form, "保存日记")
        expect(self.region(TODAY_TITLE)).to_contain_text("很长的心事")

    def test_a_draft_joins_what_was_saved_elsewhere_meanwhile(self):
        self.go("/journal")
        self.button("写成功日记").click()
        self.write(今日核心感受="平静", 其他="手机上写的")
        self.create("journal-entries", date=TODAY, feeling="平静", wins="早起", other="电脑上写的")
        self.page.reload()
        self.button("继续写").click()
        form = self.dialog("编辑成功日记")
        for label, text in (("今日核心感受", "平静"), ("今日的成功小事", "早起"), ("其他", "电脑上写的\n手机上写的")):
            expect(form.get_by_label(label)).to_have_value(text)
        self.submit(form, "保存日记")
        expect(self.region(TODAY_TITLE)).to_contain_text("手机上写的")
        self.assertEqual(len(self.entries()), 1)

    def test_a_day_has_one_entry(self):
        self.create("journal-entries", date=YESTERDAY, feeling="轻松", wins="早起")
        self.go("/journal")
        self.button("写今天的日记").click()
        form = self.write(今日的成功小事="做饭")
        pick_date(form, "日期", YESTERDAY)
        expect(form.get_by_role("alert")).to_contain_text("这一天已经写过日记。")
        expect(self.button("保存日记", form)).to_be_disabled()
        self.button("合并到那一篇", form).click()
        form = self.dialog("编辑成功日记")
        expect(form.get_by_label("今日的成功小事")).to_have_value("早起\n做饭")
        self.submit(form, "保存日记")
        expect(self.region("2026年11月21日星期六")).to_contain_text("做饭")
        (entry,) = self.entries()
        self.assertEqual((entry["feeling"], entry["wins"]), ("轻松", "早起\n做饭"))
        self.expect_no_draft()

        # An entry that is written already can move to a free day only.
        self.create("journal-entries", date=TODAY, feeling="平静")
        self.page.reload()
        self.button("编辑「11月21日的日记」").click()
        pick_date(form, "日期", TODAY)
        expect(form.get_by_role("alert")).to_contain_text("这一天已经写过日记。")
        expect(self.button("合并到那一篇", form)).to_have_count(0)
        # A new one starts on the latest free day.
        self.page.keyboard.press("Escape")
        self.button("放弃").click()
        self.button("写成功日记").click()
        expect(self.dialog("写成功日记").get_by_role("button", name="日期")).to_have_accessible_name("日期 11月20日")

    def test_an_entry_is_copied_without_its_private_part(self):
        self.create("journal-entries", date=TODAY, feeling="踏实", wins="写完总结\n跑步", event="被夸奖", emotion="开心", hope="早睡", other="不外露的心事")
        self.page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=self.origin)
        self.go("/journal")
        expected = (
            "#情绪觉察&成功日记\n1、今日核心感受：踏实\n2、今日成功小事：\n写完总结\n跑步\n3、情绪觉察时刻（一件事）：被夸奖\n"
            "      我当时的感受是：开心\n      这个情绪提醒我可能需要：\n4、明日小期待：早睡"
        )
        copy = self.button("复制整篇「11月22日的日记」")
        for refused in (False, True):
            with self.subTest(refused=refused):
                self.page.reload()
                self.page.evaluate("navigator.clipboard.writeText('')")
                if refused:  # As in some Android web views.
                    self.page.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject(new Error()) }")
                copy.click()
                expect(self.toast("日记已复制。")).to_be_visible()
                self.page.wait_for_function("async (text) => await navigator.clipboard.readText() === text", arg=expected)

    def test_entries_are_shown_month_by_month(self):
        page = self.page
        for day, feeling in (("2026-09-30", "期待"), ("2026-11-02", "累"), (YESTERDAY, "轻松")):
            self.create("journal-entries", date=day, feeling=feeling)
        self.go("/journal")
        entries = self.region("日记").get_by_role("listitem")
        expect(entries).to_have_count(2)
        choose(self.region("日记"), "筛选月份", "2026年9月")
        expect(entries).to_have_count(1)
        expect(self.region("2026年9月30日星期三")).to_contain_text("期待")
        page.reload()
        expect(entries).to_have_count(1)

        page = self.page = self.open_page("/journal?month=2026-09", **PHONE)
        page.get_by_role("link", name="9月30日").tap()
        expect(self.region("2026年9月30日星期三")).to_contain_text("期待")
        page.get_by_role("link", name="日记", exact=True).tap()
        expect(page.get_by_role("link", name="9月30日")).to_be_visible()

    def test_the_home_page_tells_whether_and_not_what(self):
        page = self.page
        self.create("journal-entries", date=YESTERDAY, feeling="不外露的感受", other="不外露的心事")
        answers = []
        page.on("response", lambda response: answers.append(response) if "/api/journal" in response.url else None)
        self.go("/")
        card = self.region("板块入口").locator('[data-module="journal"]')
        expect(card).to_contain_text("今天还没写")
        self.assertEqual([answer.url.rpartition("/")[2] for answer in answers], ["journal-summary"])
        self.assertNotIn("不外露", answers[0].text())
        card.click()
        form = self.write(今日核心感受="平静")
        self.submit(form, "保存日记")
        self.navigate("首页总览")
        expect(card).to_contain_text("今天已写")
        expect(card).to_contain_text("本月 2 篇")
        expect(page.get_by_role("main")).not_to_contain_text("平静")
        card.click()
        expect(self.region(TODAY_TITLE)).to_be_visible()


if __name__ == "__main__":
    unittest.main()
