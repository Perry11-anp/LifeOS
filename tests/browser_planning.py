import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import add_dream, add_record, isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = date(2026, 11, 22)
TOMORROW = date(2026, 11, 23)


def navigate(page, label):
    page.get_by_role("navigation").get_by_role("link", name=label, exact=True).click()


def button(page, label):
    return page.get_by_role("button", name=label, exact=True)


def add_piano_skill(page):
    """在技能数据库里新建「钢琴」，返回它的侧边预览。"""
    return add_record(page, "技能", "技能", "钢琴")


class PlanningBrowserTest(unittest.TestCase):
    def schedule_practice(self, page):
        skill = add_piano_skill(page)
        button(skill, "安排练习").click()
        selected_month = skill.get_by_label("关联月目标（可选）", exact=True).locator("option:checked")
        expect(selected_month).to_have_text("2026-11 · 弹熟第一首曲子")
        skill.get_by_label("练习名称", exact=True).fill("分手慢练")
        skill.get_by_label("执行日期", exact=True).fill(TODAY.isoformat())
        skill.get_by_label("练习难点", exact=True).fill("左手换和弦")
        skill.get_by_label("练习方法", exact=True).fill("开节拍器慢练")
        button(skill, "保存练习").click()
        expect(skill.get_by_role("listitem").filter(has_text="分手慢练")).to_contain_text("难点：左手换和弦")
        button(skill, "关闭预览").click()

    def correct_practice_and_revisit_goal(self, page):
        expect(page.get_by_role("heading", name="钢琴", level=1)).to_be_visible()
        practice = page.get_by_role("listitem").filter(has_text="分手慢练")
        expect(practice).to_contain_text("反馈：左手节奏更稳了")
        button(practice, "「分手慢练」的更多操作").click()
        page.get_by_role("menuitem", name="更正练习结果").click()
        minutes = page.get_by_label("实际时长（分钟）", exact=True)
        expect(minutes).to_have_value("30")
        minutes.fill("25")
        button(page, "保存练习").click()
        expect(practice).to_contain_text("25 分钟")
        expect(page.get_by_text("左手节奏更稳了", exact=True)).to_be_visible()
        expect(page.get_by_text("右手先分段", exact=True)).to_be_visible()

        practice.get_by_role("link", name="查看月目标", exact=True).click()
        expect(page.get_by_role("heading", name="弹熟第一首曲子", level=1)).to_be_visible()
        month = page.get_by_role("progressbar", name="弹熟第一首曲子的每日行动进度")
        expect(month).to_have_attribute("aria-valuetext", "已完成 1 / 2 项行动")
        page.get_by_role("link", name="打开弹熟 3 首曲子").click()
        result = page.get_by_role("progressbar", name="弹熟 3 首曲子的年度成果进度")
        expect(result).to_have_attribute("aria-valuetext", "0/3 首")
        expect(result).to_have_attribute("max", "3")
        achieved = page.get_by_label("已达成", exact=True)
        achieved.fill("1")
        achieved.press("Enter")
        expect(result).to_have_attribute("aria-valuetext", "1/3 首")
        page.get_by_role("link", name="打开用音乐表达自己", exact=True).click()
        expect(page.get_by_role("heading", name="用音乐表达自己", exact=True)).to_be_visible()
        page.get_by_role("link", name="弹熟 3 首曲子 2026 年 · 进行中").click()
        expect(result).to_have_attribute("aria-valuetext", "1/3 首")

    def test_a02_a03_linked_practice_is_corrected_once_and_progress_is_independent(self):
        with TemporaryDirectory() as directory, isolated_browser() as browser:
            server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: TODAY)
            with serving(server) as origin:
                page, external_requests = local_page(browser, origin)
                page.goto(origin)

                navigate(page, "人生理想")
                add_dream(page, "用音乐表达自己").get_by_role("button", name="关闭预览").click()

                navigate(page, "年度计划")
                goal = add_record(page, "年度目标", "年度目标", "弹熟 3 首曲子")
                goal.get_by_label("达成标准", exact=True).fill("能完整弹奏三首曲子")
                goal.get_by_label("关联理想", exact=True).select_option(label="用音乐表达自己")
                goal.get_by_label("数量型目标", exact=True).check()
                goal.get_by_label("单位", exact=True).fill("首")
                goal.get_by_label("目标值", exact=True).fill("3")
                goal.get_by_label("目标值", exact=True).press("Enter")
                expect(goal.get_by_role("progressbar", name="弹熟 3 首曲子的年度成果进度")).to_have_attribute("max", "3")

                goal.get_by_role("link", name="新建月目标").click()
                page.get_by_role("textbox", name="月目标名称").fill("弹熟第一首曲子")
                page.get_by_role("textbox", name="月目标名称").press("Enter")
                expect(page.get_by_label("月份", exact=True).locator("option:checked")).to_have_text("11 月")
                page.get_by_label("预期成果", exact=True).fill("独立弹完第一首")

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
                skill = add_piano_skill(page)
                progress = skill.get_by_role("progressbar", name="钢琴的练习进度")
                expect(skill.get_by_text("还没有安排或记录练习。", exact=True)).to_be_visible()
                expect(progress).to_have_attribute("value", "0")

                for count in (1, 2):
                    button(skill, "记录练习").click()
                    skill.get_by_label("练习名称", exact=True).fill("音阶")
                    skill.get_by_label("实际时长（分钟）", exact=True).fill("10")
                    button(skill, "保存练习").click()
                    expect(progress).to_have_attribute("value", str(count))
                    expect(progress).to_have_attribute("max", str(count))

                page.reload()
                expect(skill.get_by_role("listitem").filter(has_text="音阶")).to_have_count(2)
                button(skill, "关闭预览").click()
                expect(page.get_by_role("region", name="技能").get_by_role("row", name="钢琴")).to_contain_text("20")
                navigate(page, "首页总览")
                expect(page.get_by_text("今天还没有事项。", exact=True)).to_be_visible()
                page.goto(f"{origin}/#/practice/1")
                progress = page.get_by_role("progressbar", name="钢琴的练习进度")
                button(page, "安排练习").click()
                page.get_by_label("练习名称", exact=True).fill("热身")
                button(page, "保存练习").click()
                expect(progress).to_have_attribute("value", "2")
                expect(progress).to_have_attribute("max", "3")
                button(page, "完成练习").click()
                page.get_by_label("实际时长（分钟）", exact=True).fill("5")
                button(page, "保存练习").click()
                expect(progress).to_have_attribute("value", "3")
                expect(progress).to_have_attribute("max", "3")
                self.assertEqual(external_requests, [])
