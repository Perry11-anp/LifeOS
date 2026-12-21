import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)
TOMORROW = date(2026, 11, 23)


def navigate(page, label):
    page.get_by_role("navigation").get_by_role("link", name=label, exact=True).click()


def button(page, label):
    return page.get_by_role("button", name=label, exact=True)


def add_piano_skill(page):
    button(page, "新增技能").click()
    page.get_by_label("技能名称", exact=True).fill("钢琴")
    button(page, "保存技能").click()
    expect(page.get_by_role("heading", name="钢琴 · 练习概况", exact=True)).to_be_visible()


class PlanningBrowserTest(unittest.TestCase):
    def schedule_practice(self, page):
        add_piano_skill(page)
        editor = page.get_by_role("dialog", name="安排练习")
        selected_month = editor.get_by_label("关联月目标（可选）", exact=True).locator("option:checked")
        expect(selected_month).to_have_text("2026-11 · 弹熟第一首曲子")
        editor.get_by_label("练习名称", exact=True).fill("分手慢练")
        editor.get_by_label("执行日期", exact=True).fill(TODAY.isoformat())
        editor.get_by_label("练习难点", exact=True).fill("左手换和弦")
        editor.get_by_label("练习方法", exact=True).fill("开节拍器慢练")
        button(editor, "保存练习").click()
        expect(page.get_by_role("heading", name="分手慢练", exact=True)).to_be_visible()

    def correct_practice_and_revisit_goal(self, page):
        board = page.get_by_role("group", name="练习看板")
        history = board.get_by_role("region", name="练习记录")
        expect(board.get_by_role("region", name="已安排练习")).to_be_visible()
        practice = history.get_by_role("listitem").filter(has_text="分手慢练")
        expect(practice).to_have_count(1)
        expect(practice).to_contain_text("左手节奏更稳了")
        button(practice, "更正练习结果").click()
        dialog = page.get_by_role("dialog", name="更正练习结果")
        expect(dialog.get_by_text("分手慢练", exact=True)).to_be_visible()
        minutes = dialog.get_by_label("实际时长（分钟）", exact=True)
        expect(minutes).to_have_value("30")
        minutes.fill("25")
        button(dialog, "保存练习").click()
        expect(dialog).to_have_count(0)
        expect(page.get_by_text("1 次练习 · 累计 25 分钟", exact=True)).to_be_visible()
        expect(practice).to_have_count(1)
        overview = page.get_by_role("region", name="练习概况")
        expect(overview.get_by_text("左手节奏更稳了", exact=True)).to_be_visible()

        practice.get_by_role("link", name="查看月目标", exact=True).click()
        expect(page.get_by_role("heading", name="弹熟第一首曲子", exact=True)).to_be_visible()
        month = page.get_by_role("article", name="月计划详情")
        expect(month.get_by_text("已完成 1 / 2 项行动", exact=True)).to_be_visible()
        expect(page.get_by_role("region", name="年度目标详情").get_by_text("0/3 首", exact=True)).to_be_visible()
        result = page.get_by_role("region", name="年度目标详情").get_by_role("progressbar", name="年度成果进度")
        expect(result).to_have_attribute("value", "0")
        expect(result).to_have_attribute("max", "3")
        button(page, "编辑年度目标").click()
        page.get_by_label("已达成值", exact=True).fill("1")
        button(page, "保存年度目标").click()
        expect(page.get_by_role("region", name="年度目标详情").get_by_text("1/3 首", exact=True)).to_be_visible()
        expect(result).to_have_attribute("value", "1")
        page.get_by_role("link", name="查看关联理想", exact=True).click()
        expect(page.get_by_role("heading", name="用音乐表达自己", exact=True)).to_be_visible()
        page.get_by_role("link", name="弹熟 3 首曲子 2026 年").click()
        expect(page.get_by_role("region", name="年度目标详情").get_by_text("1/3 首", exact=True)).to_be_visible()

    def test_a02_a03_linked_practice_is_corrected_once_and_progress_is_independent(self):
        with TemporaryDirectory() as directory, isolated_browser() as browser:
            server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
            with serving(server) as origin:
                page, external_requests = local_page(browser, origin)
                page.goto(origin)

                navigate(page, "人生理想")
                button(page, "新建理想").click()
                page.get_by_label("理想名称", exact=True).fill("用音乐表达自己")
                button(page, "保存理想").click()
                expect(page.get_by_role("heading", name="用音乐表达自己", exact=True)).to_be_visible()

                navigate(page, "年度计划")
                button(page, "新建年度目标").click()
                page.get_by_label("年度目标名称", exact=True).fill("弹熟 3 首曲子")
                page.get_by_label("达成标准", exact=True).fill("能完整弹奏三首曲子")
                page.get_by_label("关联理想", exact=True).select_option(label="用音乐表达自己")
                page.get_by_label("数量型目标", exact=True).check()
                page.get_by_label("单位", exact=True).fill("首")
                page.get_by_label("目标值", exact=True).fill("3")
                button(page, "保存年度目标").click()

                button(page, "新建月目标").click()
                page.get_by_label("计划月份", exact=True).fill("2026-11")
                page.get_by_label("月目标名称", exact=True).fill("弹熟第一首曲子")
                page.get_by_label("预期成果", exact=True).fill("独立弹完第一首")
                button(page, "保存月目标").click()

                button(page, "安排每日行动").click()
                page.get_by_label("行动名称", exact=True).fill("整理乐谱")
                page.get_by_label("执行日期", exact=True).fill(TODAY.isoformat())
                button(page, "保存行动").click()
                expect(page.get_by_text("整理乐谱", exact=True)).to_be_visible()

                page.get_by_role("link", name="安排练习", exact=True).click()
                self.schedule_practice(page)

                navigate(page, "首页总览")
                page.get_by_role("textbox", name="事项名称", exact=True).fill("取快递")
                button(page, "添加事项").click()
                page.get_by_role("checkbox", name="为「取快递」标记完成").click()
                expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()

                practice = page.get_by_role("listitem").filter(has_text="分手慢练")
                expect(practice).to_have_count(1)
                expect(practice.get_by_text("刻意练习", exact=True)).to_be_visible()
                practice.get_by_role("checkbox", name="为「分手慢练」标记完成").click()
                page.get_by_label("实际时长（分钟）", exact=True).fill("30")
                page.get_by_label("练习反馈", exact=True).fill("左手节奏更稳了")
                page.get_by_label("下次改进点", exact=True).fill("右手先分段")
                button(page, "保存练习").click()
                expect(practice.get_by_role("checkbox", name="「分手慢练」已完成")).to_be_checked()

                practice.get_by_role("link", name="查看来源", exact=True).click()
                self.correct_practice_and_revisit_goal(page)

                navigate(page, "首页总览")
                expect(practice).to_have_count(1)
                expect(practice).to_contain_text("25 分钟")
                ordinary = page.get_by_role("listitem").filter(has_text="整理乐谱")
                button(ordinary, "改期").click()
                page.get_by_label("新的执行日期", exact=True).fill(TOMORROW.isoformat())
                button(page, "保存改期").click()
                expect(ordinary).to_have_count(0)
                page.get_by_label("查看日期", exact=True).fill(TOMORROW.isoformat())
                expect(ordinary).to_be_visible()
                expect(practice).to_have_count(0)
                button(page, "返回今天").click()
                expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
                expect(practice).to_have_count(1)
                self.assertEqual(external_requests, [])

    def test_two_direct_practices_add_results_without_creating_daily_actions(self):
        with TemporaryDirectory() as directory, isolated_browser() as browser:
            server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
            with serving(server) as origin:
                page, external_requests = local_page(browser, origin)
                page.goto(origin)
                navigate(page, "刻意练习")
                add_piano_skill(page)
                progress = page.get_by_role("progressbar", name="练习完成进度")
                expect(page.get_by_text("该技能还没有安排或记录练习。", exact=True)).to_be_visible()
                expect(progress).to_have_attribute("value", "0")

                for count in (1, 2):
                    button(page, "记录练习").click()
                    editor = page.get_by_role("dialog", name="记录练习")
                    editor.get_by_label("练习名称", exact=True).fill("音阶")
                    editor.get_by_label("实际时长（分钟）", exact=True).fill("10")
                    button(editor, "保存练习").click()
                    expect(page.get_by_text(f"{count} 次练习 · 累计 {count * 10} 分钟", exact=True)).to_be_visible()
                    expect(progress).to_have_attribute("value", str(count))
                    expect(progress).to_have_attribute("max", str(count))

                page.reload()
                expect(page.get_by_role("heading", name="音阶", exact=True)).to_have_count(2)
                navigate(page, "首页总览")
                expect(page.get_by_text("今天还没有事项。", exact=True)).to_be_visible()
                navigate(page, "刻意练习")
                button(page, "安排练习").click()
                editor = page.get_by_role("dialog", name="安排练习")
                editor.get_by_label("练习名称", exact=True).fill("热身")
                button(editor, "保存练习").click()
                expect(progress).to_have_attribute("value", "2")
                expect(progress).to_have_attribute("max", "3")
                button(page, "完成练习").click()
                page.get_by_label("实际时长（分钟）", exact=True).fill("5")
                button(page, "保存练习").click()
                expect(progress).to_have_attribute("value", "3")
                expect(progress).to_have_attribute("max", "3")
                self.assertEqual(external_requests, [])
