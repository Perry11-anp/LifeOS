from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC = Path(__file__).resolve().parents[1] / "frontend" / "dist"


class HealthBrowserTest(unittest.TestCase):
    def test_delete_health_data_occurrence_and_schedule(self):
        directory = self.enterContext(TemporaryDirectory())
        today = date(2026, 11, 22)
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC, today=lambda: today)
        with serving(server) as origin, isolated_browser() as browser:
            page, external = local_page(browser, origin)
            weight = page.request.post(f"{origin}/api/health-records", data={
                "kind": "weight", "date": str(today), "value": 7030,
            })
            self.assertTrue(weight.ok)
            schedule = page.request.post(f"{origin}/api/health-schedules", data={
                "name": "游泳", "startsOn": str(today), "intervalDays": 7,
            })
            self.assertTrue(schedule.ok)
            page.goto(f"{origin}/#/health")
            confirmation = page.get_by_role("alertdialog")
            pending = page.get_by_role("region", name="待完成运动")
            pending.get_by_role("button", name="完成运动", exact=True).click()
            dialog = page.get_by_role("dialog", name="完成运动")
            expect(dialog.get_by_text("游泳", exact=True)).to_be_visible()
            dialog.get_by_label("实际时长（分钟）").fill("30")
            dialog.get_by_role("button", name="保存运动结果").click()
            history = page.get_by_role("list", name="健康记录历史")
            exercise = history.get_by_role("listitem").filter(has_text="游泳")
            exercise.get_by_role("button", name="删除运动结果").click()
            confirmation.get_by_role("button", name="确认删除").click()
            expect(pending).to_contain_text("游泳")
            expect(exercise).to_have_count(0)

            weight_row = history.get_by_role("listitem").filter(has_text="体重")
            weight_row.get_by_role("button", name="删除健康记录").click()
            confirmation.get_by_role("button", name="取消删除").click()
            expect(weight_row).to_be_visible()
            weight_row.get_by_role("button", name="删除健康记录").click()
            confirmation.get_by_role("button", name="确认删除").click()
            expect(weight_row).to_have_count(0)

            page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
            home_activity = page.get_by_role("listitem").filter(has_text="游泳")
            home_activity.get_by_role("button", name="删除本次运动").click()
            confirmation.get_by_role("button", name="确认删除").click()
            expect(home_activity).to_have_count(0)
            page.reload()
            expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
            expect(home_activity).to_have_count(0)

            page.get_by_role("navigation").get_by_role("link", name="健康管理").click()
            page.get_by_label("查看安排日期").fill("2026-11-29")
            expect(pending).to_contain_text("游泳")
            page.get_by_text("全部运动安排", exact=True).click()
            page.get_by_role("button", name="删除运动安排").click()
            confirmation.get_by_role("button", name="确认删除").click()
            expect(page.get_by_text("所选日期没有运动安排。")).to_be_visible()
            self.assertEqual(external, [])

    def test_long_record_name_wraps_inside_the_list_at_320px(self):
        directory = self.enterContext(TemporaryDirectory())
        today = date(2026, 11, 22)
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC, today=lambda: today)
        name = "Portfolio-https://example.com/photography/2026/night-series/final-selection-v12"
        with serving(server) as origin, isolated_browser() as browser:
            page, external = local_page(
                browser, origin, viewport={"width": 320, "height": 720}, is_mobile=True, has_touch=True,
            )
            for kind, value, record_name in (("exercise", 45, name), ("weight", 7030, None)):
                payload = {"kind": kind, "date": str(today), "value": value}
                if record_name:
                    payload["name"] = record_name
                self.assertTrue(page.request.post(f"{origin}/api/health-records", data=payload).ok)
            page.goto(f"{origin}/#/health")
            history = page.get_by_role("list", name="健康记录历史")
            rows = history.get_by_role("listitem")
            expect(rows.filter(has_text="Portfolio-")).to_be_visible()

            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
            for row in (rows.filter(has_text="Portfolio-"), rows.filter(has_text="体重")):
                title = row.locator("strong").bounding_box()
                more = row.get_by_role("button", name="更多健康记录操作").bounding_box()
                self.assertLessEqual(more["x"] + more["width"], 320)
                overlaps = (title["x"] < more["x"] + more["width"] and more["x"] < title["x"] + title["width"]
                            and title["y"] < more["y"] + more["height"] and more["y"] < title["y"] + title["height"])
                self.assertFalse(overlaps)
            self.assertEqual(external, [])

    def test_record_filter_is_a_segmented_control(self):
        directory = self.enterContext(TemporaryDirectory())
        today = date(2026, 11, 22)
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC, today=lambda: today)
        with serving(server) as origin, isolated_browser() as browser:
            page, external = local_page(browser, origin, viewport={"width": 1440, "height": 900})
            for record in (
                {"kind": "weight", "value": 7030}, {"kind": "sleep", "value": 420},
                {"kind": "exercise", "name": "跑步", "value": 30},
            ):
                response = page.request.post(f"{origin}/api/health-records", data={**record, "date": str(today)})
                self.assertTrue(response.ok, response.text())
            page.goto(f"{origin}/#/health")
            control = page.get_by_role("radiogroup", name="筛选记录")
            history = page.get_by_role("list", name="健康记录历史").get_by_role("listitem")
            names = ("全部", "体重", "睡眠", "运动")
            choices = [control.get_by_role("radio", name=name, exact=True) for name in names]
            segments = [control.locator("label", has_text=name) for name in names]
            expect(choices[0]).to_be_checked()
            expect(history).to_have_count(3)
            bounds = control.bounding_box()
            self.assertEqual(bounds["height"], 40)
            self.assertEqual(len({segment.bounding_box()["width"] for segment in segments}), 1)

            segments[2].click()
            expect(choices[2]).to_be_checked()
            expect(choices[0]).not_to_be_checked()
            expect(history).to_have_count(1)
            expect(history).to_contain_text("420 分钟")
            # The checked choice alone rides the glass thumb.
            expect(segments[0]).to_have_css("box-shadow", "none")
            expect(segments[2]).not_to_have_css("box-shadow", "none")
            self.assertEqual(control.bounding_box()["width"], bounds["width"])

            # Arrow keys move the choice as in any radio group.
            choices[2].focus()
            page.keyboard.press("ArrowRight")
            expect(choices[3]).to_be_checked()
            expect(history).to_have_count(1)
            expect(history).to_contain_text("跑步")

            page.set_viewport_size({"width": 390, "height": 844})
            expect(control).to_be_visible()
            self.assertEqual(control.bounding_box()["height"], 44)
            self.assertEqual(external, [])

    def test_a05_two_measurements_one_result_and_later_occurrences(self):
        directory = self.enterContext(TemporaryDirectory())
        today = date(2026, 11, 22)
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC, today=lambda: today)
        with serving(server) as origin, isolated_browser() as browser:
            page, external = local_page(browser, origin)
            page.goto(origin)
            nav = page.get_by_role("navigation")
            nav.get_by_role("link", name="健康管理").click()
            for day, value in (("2026-11-20", "70.75"), ("2026-11-22", "70.3")):
                page.get_by_role("button", name="记录健康数据").click()
                page.get_by_label("记录日期").fill(day)
                page.get_by_label("体重（公斤）").fill(value)
                page.get_by_role("button", name="保存健康记录").click()
                expect(page.get_by_text(f"{day} · {value} 公斤")).to_be_visible()
            expect(page.get_by_role("img", name="体重趋势")).to_be_visible()
            desktop = page.viewport_size
            page.set_viewport_size({"width": 320, "height": 720})
            page.wait_for_function("""() => {
                const canvas = document.querySelector('canvas[aria-label="体重趋势"]')
                const bounds = canvas.getBoundingClientRect()
                return Math.abs(canvas.width / devicePixelRatio - bounds.width) <= 1
                    && Math.abs(canvas.height / devicePixelRatio - bounds.height) <= 1
            }""")
            page.set_viewport_size(desktop)
            page.get_by_role("button", name="安排运动").click()
            page.get_by_label("安排的运动项目").fill("慢跑")
            page.get_by_label("重复频率").select_option("7")
            page.get_by_role("button", name="保存运动安排").click()
            expect(page.get_by_role("list", name="待完成运动").get_by_text("慢跑")).to_be_visible()
            progress = page.get_by_role("progressbar", name="当日运动完成进度")
            expect(progress).to_have_attribute("max", "1")
            expect(progress).to_have_attribute("value", "0")

            nav.get_by_role("link", name="首页总览").click()
            expect(page.get_by_role("region", name="今日事项").get_by_text("70.3 公斤")).to_have_count(0)
            activity = page.get_by_role("listitem").filter(has_text="慢跑")
            expect(activity).to_have_count(1)
            activity.get_by_role("button", name="完成运动").click()
            dialog = page.get_by_role("dialog", name="完成运动")
            dialog.get_by_label("实际时长（分钟）").fill("30")
            dialog.get_by_role("button", name="保存运动结果").click()
            expect(activity).to_contain_text("已完成 · 30 分钟")
            activity.get_by_role("link", name="查看来源").click()
            board = page.get_by_role("group", name="当日运动看板")
            expect(board.get_by_role("region", name="已完成运动").get_by_text("慢跑")).to_be_visible()
            expect(progress).to_have_attribute("value", "1")
            history = page.get_by_role("list", name="健康记录历史")
            exercise = history.get_by_role("listitem").filter(has_text="慢跑")
            expect(exercise).to_have_count(1)
            exercise.get_by_role("button", name="更正记录").click()
            page.get_by_label("运动时长（分钟）").fill("25")
            page.get_by_role("button", name="保存健康记录").click()
            expect(exercise).to_contain_text("25 分钟")
            page.get_by_label("查看安排日期").fill("2026-11-29")
            upcoming = page.get_by_role("list", name="待完成运动").get_by_role("listitem")
            expect(upcoming).to_contain_text("待完成")
            expect(progress).to_have_attribute("value", "0")
            upcoming.get_by_role("button", name="改期").click()
            upcoming.get_by_label("新的运动日期").fill("2026-11-30")
            upcoming.get_by_role("button", name="保存运动改期").click()
            expect(upcoming).to_have_count(0)
            expect(page.get_by_text("所选日期没有运动安排。", exact=True)).to_be_visible()
            expect(progress).to_have_attribute("value", "0")
            page.get_by_label("查看安排日期").fill("2026-11-30")
            expect(upcoming).to_contain_text("原定 2026-11-29")
            page.get_by_label("查看安排日期").fill("2026-12-06")
            expect(upcoming).to_contain_text("待完成")
            today = date(2026, 11, 30)
            nav.get_by_role("link", name="首页总览").click()
            expect(page.get_by_role("listitem").filter(has_text="原定 2026-11-29")).to_have_count(1)
            self.assertEqual(external, [])
