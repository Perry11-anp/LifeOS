from datetime import date
import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, PHONE, pick_date


class HealthBrowserTest(BrowserTest):
    def history(self, text):
        return self.page.get_by_role("list", name="健康记录").get_by_role("listitem").filter(has_text=text)

    def complete(self, name, minutes):
        self.page.get_by_role("checkbox", name=f"为「{name}」标记完成").click()
        form = self.dialog("完成运动")
        expect(form.get_by_text(name, exact=True)).to_be_visible()
        form.get_by_label("运动时长（分钟）").fill(str(minutes))
        self.submit(form, "保存运动结果")

    def test_delete_records_results_occurrences_and_the_schedule(self):
        page = self.page
        day = str(self.today)
        self.create("health-records", kind="weight", date=day, value=7030)
        self.create("health-schedules", name="游泳", startsOn=day, intervalDays=7)
        self.go("/health")
        planned = self.region("活动安排")
        self.complete("游泳", 30)
        self.delete(self.button("删除运动结果「11月22日的游泳」"), "11月22日的游泳")
        expect(self.history("游泳")).to_have_count(0)
        expect(planned.get_by_role("checkbox", name="为「游泳」标记完成")).not_to_be_checked()

        weight = self.history("体重")
        self.button("删除「11月22日的体重」").click()
        self.button("取消", self.dialog("删除「11月22日的体重」？")).click()
        expect(weight).to_be_visible()
        self.delete(self.button("删除「11月22日的体重」"), "11月22日的体重")
        expect(weight).to_have_count(0)

        self.navigate("首页总览")
        self.button("删除本次运动「游泳」").click()
        question = page.get_by_role("dialog")
        expect(question).to_contain_text("其他日期的运动安排会保留。")
        self.button("删除", question).click()
        expect(self.row("游泳")).to_have_count(0)
        page.reload()
        expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
        expect(self.row("游泳")).to_have_count(0)

        self.navigate("健康管理")
        pick_date(page, "查看安排日期", "2026-11-29")
        expect(planned.get_by_role("checkbox", name="为「游泳」标记完成")).to_be_visible()
        page.get_by_text("全部运动安排").click()
        self.delete(self.button("删除「游泳」"), "游泳")
        expect(page.get_by_text("这一天没有运动安排。")).to_be_visible()

    def test_long_names_wrap_inside_the_list_at_320px(self):
        page = self.page = self.open_page(**{**PHONE, "viewport": {"width": 320, "height": 720}})
        name = "Portfolio-https://example.com/photography/2026/night-series/final-selection-v12"
        day = str(self.today)
        self.create("health-records", kind="exercise", date=day, value=45, name=name)
        self.create("health-records", kind="weight", date=day, value=7030)
        self.go("/health")
        expect(self.history("Portfolio-")).to_be_visible()
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
        for text, label in (("Portfolio-", name), ("体重", "体重")):
            title = self.history(text).get_by_role("paragraph").first.bounding_box()
            more = self.button(f"「11月22日的{label}」的更多操作").bounding_box()
            self.assertLessEqual(more["x"] + more["width"], 320)
            self.assertLessEqual(title["x"] + title["width"], more["x"])

    def test_the_record_filter_is_a_segmented_control(self):
        page = self.page
        day = str(self.today)
        for record in ({"kind": "weight", "value": 7030}, {"kind": "sleep", "value": 420}, {"kind": "exercise", "name": "跑步", "value": 30}):
            self.create("health-records", date=day, **record)
        self.go("/health")
        control = page.get_by_role("radiogroup", name="筛选记录")
        rows = page.get_by_role("list", name="健康记录").get_by_role("listitem")
        names = ("全部", "体重", "睡眠", "运动")
        choices = [control.get_by_role("radio", name=name, exact=True) for name in names]
        expect(choices[0]).to_be_checked()
        expect(rows).to_have_count(3)
        bounds = control.bounding_box()
        self.assertEqual(bounds["height"], 42)
        widths = [segment.bounding_box()["width"] for segment in control.locator("label").all()]
        self.assertLess(max(widths) - min(widths), 0.1)

        # The thumb slides under the choice, and the control keeps its size.
        thumb = control.locator("span[aria-hidden]")
        control.locator("label", has_text="睡眠").click()
        expect(choices[2]).to_be_checked()
        expect(rows).to_have_count(1)
        expect(rows).to_contain_text("7 小时")
        segment = control.locator("label", has_text="睡眠").bounding_box()
        page.wait_for_function("([thumb, x]) => Math.abs(thumb.getBoundingClientRect().x - x) < 0.5", arg=[thumb.element_handle(), segment["x"]])
        self.assertEqual(control.bounding_box()["width"], bounds["width"])

        # Arrow keys move the choice as in any radio group.
        choices[2].focus()
        page.keyboard.press("ArrowRight")
        expect(choices[3]).to_be_checked()
        expect(rows).to_contain_text("跑步")

        phone = self.page = self.open_page("/health", **PHONE)
        self.assertEqual(phone.get_by_role("radiogroup", name="筛选记录").bounding_box()["height"], 48)

    def test_a05_two_measurements_one_result_and_later_occurrences(self):
        page = self.page
        self.go("/")
        self.navigate("健康管理")
        for day, shown, value in (("2026-11-20", "11月20日", "70.75"), ("2026-11-22", "11月22日", "70.3")):
            self.button("记录健康数据").first.click()
            form = self.dialog("记录健康数据")
            form.get_by_label("体重（公斤）").fill(value)
            pick_date(form, "记录日期", day)
            self.submit(form, "保存健康记录")
            expect(self.history(shown)).to_contain_text(f"{value} 公斤")
        trend = page.get_by_role("img", name="体重趋势: 11月20日 70.75 公斤 → 11月22日 70.3 公斤")
        expect(trend).to_be_visible()
        desktop = page.viewport_size
        page.set_viewport_size({"width": 320, "height": 720})
        page.wait_for_function("(chart) => chart.getBoundingClientRect().right <= innerWidth", arg=trend.element_handle())
        page.set_viewport_size(desktop)

        self.button("安排运动").click()
        form = self.dialog("安排运动")
        form.get_by_label("运动项目").fill("慢跑")
        form.get_by_role("radio", name="每周").check()
        self.submit(form, "保存运动安排")
        planned = self.region("活动安排")
        occurrence = planned.get_by_role("listitem").filter(has_text="慢跑").first
        expect(occurrence).to_be_visible()
        progress = page.get_by_role("progressbar", name="当日运动完成进度")
        self.expect_progress(progress, 0, 1)

        self.navigate("首页总览")
        activity = self.row("慢跑")
        expect(activity).to_have_count(1)
        self.complete("慢跑", 30)
        expect(activity).to_contain_text("已完成 30 分钟")
        activity.get_by_role("link", name="查看来源：健康管理").click()
        expect(planned.get_by_role("checkbox", name="「慢跑」已完成")).to_be_checked()
        self.expect_progress(progress, 1, 1)
        exercise = self.history("慢跑")
        expect(exercise).to_have_count(1)
        self.button("更正记录「11月22日的慢跑」").click()
        form = self.dialog("更正记录")
        form.get_by_label("运动时长（分钟）").fill("25")
        self.submit(form, "保存健康记录")
        expect(exercise).to_contain_text("25 分钟")

        pick_date(page, "查看安排日期", "2026-11-29")
        self.expect_progress(progress, 0, 1)
        self.button("改期「慢跑」").click()
        pick = page.get_by_role("textbox", name="输入日期")
        pick.fill("2026-11-30")
        pick.press("Enter")
        expect(page.get_by_text("这一天没有运动安排。")).to_be_visible()
        self.button("后一天").click()
        expect(occurrence).to_contain_text("原定11月29日")
        pick_date(page, "查看安排日期", "2026-12-06")
        expect(page.get_by_role("checkbox", name="为「慢跑」标记完成")).not_to_be_checked()

        self.today = date(2026, 11, 30)
        self.navigate("首页总览")
        expect(self.row("原定11月29日")).to_have_count(1)


if __name__ == "__main__":
    unittest.main()
