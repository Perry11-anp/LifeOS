import re
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"


class AnnualPlanBrowserTest(unittest.TestCase):
    def test_link_existing_goal_from_another_year_to_new_dream(self):
        with TemporaryDirectory() as directory:
            server = create_server(
                "127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR,
                today=lambda: date(2026, 11, 22),
            )
            with serving(server) as origin, isolated_browser() as browser:
                page, _ = local_page(browser, origin)
                page.goto(f"{origin}/#/annual-plan?year=2025")
                page.get_by_role("button", name="新建年度目标", exact=True).click()
                page.get_by_label("年度目标名称").fill("整理相册")
                page.get_by_label("阶段成果").fill("已完成初选")
                page.get_by_label("优先级", exact=True).fill("本季优先")
                page.get_by_role("button", name="保存年度目标").click()
                expect(page.get_by_role("heading", name="整理相册", exact=True)).to_be_visible()
                page.get_by_role("link", name="人生理想", exact=True).click()
                page.get_by_role("button", name="新建理想", exact=True).click()
                page.get_by_label("理想名称").fill("保留家庭记忆")
                page.get_by_role("button", name="保存理想").click()
                dream_board = page.get_by_role("group", name="理想看板")
                unlinked = dream_board.get_by_role("region", name="待关联年度目标")
                expect(unlinked.get_by_role("link", name="保留家庭记忆")).to_be_visible()
                page.get_by_role("combobox", name="已有年度目标").select_option(label="2025 年 · 整理相册")
                page.get_by_role("button", name="关联已有目标").click()
                linked = page.get_by_role("region", name="理想详情").get_by_role("link", name="整理相册")
                expect(linked).to_be_visible()
                page.reload()
                expect(dream_board.get_by_role("region", name="已有年度目标").get_by_role(
                    "link", name="保留家庭记忆",
                )).to_be_visible()
                linked.click()
                expect(page.get_by_role("heading", name="2025 年目标")).to_be_visible()
                expect(page.get_by_text("已完成初选")).to_be_visible()
                expect(page.get_by_text("本季优先", exact=True)).to_be_visible()
                page.get_by_role("button", name="编辑年度目标").click()
                page.get_by_label("优先级", exact=True).fill("周末安排")
                page.get_by_role("button", name="保存年度目标").click()
                expect(page.get_by_text("周末安排", exact=True)).to_be_visible()
                page.reload()
                expect(page.get_by_text("周末安排", exact=True)).to_be_visible()
                page.get_by_role("link", name="查看关联理想").click()
                expect(page.get_by_role("heading", name="保留家庭记忆")).to_be_visible()
                page.get_by_role("button", name="新建理想", exact=True).click()
                page.get_by_label("理想名称").fill("建立家庭档案")
                page.get_by_role("button", name="保存理想").click()
                page.get_by_role("combobox", name="已有年度目标").select_option(
                    label="2025 年 · 整理相册（当前关联 保留家庭记忆）",
                )
                page.get_by_role("button", name="关联已有目标").click()
                linked.click()
                page.get_by_role("button", name="编辑年度目标").click()
                expect(page.get_by_role("combobox", name="关联理想").locator("option:checked")).to_have_text("建立家庭档案")
                page.get_by_role("combobox", name="关联理想").select_option(label="保留家庭记忆")
                page.get_by_role("button", name="保存年度目标").click()
                page.get_by_role("link", name="查看关联理想").click()
                expect(page.get_by_role("heading", name="保留家庭记忆")).to_be_visible()
                page.get_by_role("button", name="解除关联：整理相册").click()
                expect(linked).to_have_count(0)
                page.reload()
                expect(unlinked.get_by_role("link", name="保留家庭记忆")).to_be_visible()

    def test_existing_practice_can_be_linked_from_a_month_and_unlinked_from_practice(self):
        with TemporaryDirectory() as directory:
            server = create_server(
                "127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR,
                today=lambda: date(2026, 11, 22),
            )
            with serving(server) as origin, isolated_browser() as browser:
                page, _ = local_page(browser, origin)

                def create(resource, data):
                    response = page.request.post(f"{origin}/api/{resource}", data=data)
                    self.assertTrue(response.ok, response.text())
                    return response.json()

                year = create("annual-goals", {"year": 2026, "title": "演奏一首曲子"})
                second = create("annual-goals", {"year": 2026, "title": "练习音阶"})
                month = create("month-goals", {"annualGoalId": year["id"], "month": "2026-11", "title": "练指法"})
                skill = create("skills", {"name": "钢琴"})
                practice = create("actions", {
                    "kind": "practice", "title": "节拍器慢练", "date": "2026-11-22", "skillId": skill["id"],
                })
                daily = create("actions", {"title": "检查琴谱"})
                month_url = f"{origin}/#/annual-plan?year=2026&month={month['id']}"
                page.goto(month_url)
                page.get_by_role("button", name="关联已有每日事项").click()
                page.get_by_role("combobox", name="已有每日事项").select_option(str(daily["id"]))
                page.get_by_role("button", name="保存事项关联").click()
                daily_row = page.get_by_role("listitem").filter(has=page.get_by_text("检查琴谱", exact=True))
                expect(daily_row.get_by_text("检查琴谱", exact=True)).to_be_visible()
                daily_row.get_by_role("button", name="解除事项关联").click()
                expect(daily_row).to_have_count(0)
                page.get_by_text("关联已有练习", exact=True).click()
                page.get_by_role("combobox", name="已有练习").select_option(str(practice["id"]))
                page.get_by_role("button", name="保存练习关联").click()
                month_details = page.get_by_role("article", name="月计划详情")
                expect(month_details.get_by_text("已完成 0 / 1 项行动")).to_be_visible()
                page.get_by_role("button", name="编辑月目标").click()
                page.get_by_role("combobox", name="所属年度目标").select_option(str(second["id"]))
                page.get_by_role("button", name="保存月目标").click()
                expect(page.get_by_role("region", name="年度目标详情").get_by_role("heading", name="练习音阶")).to_be_visible()
                month_details.get_by_role("link", name="查看练习", exact=True).click()
                page.get_by_role("button", name="更正练习信息").click()
                page.get_by_role("combobox", name="关联月目标（可选）").select_option(label="无关联")
                page.get_by_role("button", name="保存练习").click()
                expect(page.get_by_role("link", name="查看月目标", exact=True)).to_have_count(0)
                page.goto(month_url)
                expect(month_details.get_by_text("还没有关联行动。")).to_be_visible()

    def test_year_goal_and_month_progress_follow_completion_and_actual_links(self):
        with TemporaryDirectory() as directory:
            server = create_server(
                "127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR,
                today=lambda: date(2026, 11, 22),
            )
            with serving(server) as origin, isolated_browser() as browser:
                page, external_requests = local_page(browser, origin)

                def create(resource, data):
                    response = page.request.post(f"{origin}/api/{resource}", data=data)
                    self.assertTrue(response.ok, response.text())
                    return response.json()["id"]

                def complete_action(action_id, data):
                    response = page.request.patch(f"{origin}/api/actions/{action_id}", data=data)
                    self.assertTrue(response.ok, response.text())

                def progress(scope, label, completed, total):
                    bar = scope.get_by_role("progressbar", name=label, exact=True)
                    expect(bar).to_have_attribute("max", str(total))
                    expect(bar).to_have_attribute("value", str(completed))

                annual = create("annual-goals", {"year": 2026, "title": "创作五首曲子", "unit": "首", "target": 5, "achieved": 2})
                other = create("annual-goals", {"year": 2026, "title": "熟悉乐器", "completed": True})
                create("annual-goals", {"year": 2025, "title": "旧目标", "completed": True})
                november = create("month-goals", {"annualGoalId": annual, "month": "2026-11", "title": "录制曲子"})
                december = create("month-goals", {"annualGoalId": annual, "month": "2026-12", "title": "合奏"})
                create("month-goals", {"annualGoalId": annual, "month": "2026-10", "title": "整理谱架"})
                other_month = create("month-goals", {"annualGoalId": other, "month": "2026-11", "title": "调音"})
                completed = create("actions", {
                    "kind": "plan", "title": "录制第一稿", "monthGoalId": november, "date": "2026-11-22",
                })
                complete_action(completed, {"completed": True})
                create("actions", {"kind": "plan", "title": "录制第二稿", "monthGoalId": november, "date": "2026-12-02"})
                create("actions", {"kind": "plan", "title": "调整琴弦", "monthGoalId": other_month, "date": "2026-11-22"})
                create("actions", {"title": "无关每日事项"})
                skill = create("skills", {"name": "钢琴"})
                scheduled = create("actions", {
                    "kind": "practice", "title": "按计划练习", "skillId": skill, "monthGoalId": december, "date": "2026-12-01",
                })
                result = {"minutes": 20, "practicedOn": "2026-12-01"}
                complete_action(scheduled, {"result": result})
                create("actions", {"kind": "practice", "title": "临时练习", "skillId": skill, "monthGoalId": december, "result": result})

                page.goto(f"{origin}/#/annual-plan?year=2026&month={november}")
                goals = page.get_by_role("region", name="年度目标列表")
                item = goals.get_by_role("link", name=re.compile("^创作五首曲子"))
                details = page.get_by_role("region", name="年度目标详情")
                months = details.get_by_role("region", name="月目标")
                month = details.get_by_role("article", name="月计划详情")

                def month_link(name):
                    return months.get_by_role("link", name=re.compile(f"^{name}"))

                progress(goals, "年度目标完成进度", 1, 2)
                expect(item).to_have_attribute("aria-current", "true")
                expect(item).to_contain_text("2/5 首")
                expect(goals.get_by_role("link", name=re.compile("^熟悉乐器"))).to_contain_text("已完成")
                progress(details, "年度成果进度", 2, 5)
                progress(details, "关联行动进度", 2, 3)
                progress(month, "月目标行动完成进度", 1, 2)
                for name, summary in (
                    ("录制曲子", "2026-11 · 1/2 项行动"), ("合奏", "2026-12 · 1/1 项行动"), ("整理谱架", "2026-10 · 无行动"),
                ):
                    expect(month_link(name)).to_contain_text(summary)

                edit_action = month.get_by_role("listitem").filter(has=page.get_by_text("录制第二稿", exact=True))
                edit_action.get_by_role("button", name="更正行动").click()
                action_dialog = page.get_by_role("dialog", name="更正行动")
                action_dialog.get_by_role("checkbox", name="行动已完成").check()
                action_dialog.get_by_role("button", name="保存行动").click()
                expect(action_dialog).to_have_count(0)
                progress(month, "月目标行动完成进度", 2, 2)
                expect(month_link("录制曲子")).to_contain_text("2/2 项行动")
                progress(details, "关联行动进度", 3, 3)
                progress(details, "年度成果进度", 2, 5)
                progress(goals, "年度目标完成进度", 1, 2)

                details.get_by_role("button", name="编辑年度目标").click()
                goal_dialog = page.get_by_role("dialog", name="编辑年度目标")
                goal_dialog.get_by_label("已达成值", exact=True).fill("5")
                goal_dialog.get_by_role("button", name="保存年度目标").click()
                expect(goal_dialog).to_have_count(0)
                progress(goals, "年度目标完成进度", 2, 2)
                expect(item).to_contain_text("5/5 首")
                page.reload()
                progress(goals, "年度目标完成进度", 2, 2)
                progress(details, "年度成果进度", 5, 5)
                progress(details, "关联行动进度", 3, 3)
                progress(month, "月目标行动完成进度", 2, 2)
                goals.get_by_role("link", name=re.compile("^熟悉乐器")).click()
                expect(details.get_by_role("heading", name="熟悉乐器", exact=True)).to_be_visible()
                progress(details, "关联行动进度", 0, 1)
                self.assertEqual(external_requests, [])

    def test_year_switch_and_month_review_preserve_qualitative_goal_and_action(self):
        with TemporaryDirectory() as directory:
            server = create_server(
                "127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR,
                today=lambda: date(2026, 11, 22),
            )
            with serving(server) as origin, isolated_browser() as browser:
                page, external_requests = local_page(browser, origin)
                page.goto(origin)
                page.get_by_role("navigation").get_by_role("link", name="人生理想").click()
                page.get_by_role("button", name="新建理想", exact=True).click()
                page.get_by_role("textbox", name="理想名称").fill("保持阅读")
                page.get_by_role("textbox", name="为什么重要").fill("记录自己的思考")
                page.get_by_role("button", name="保存理想").click()
                page.get_by_role("button", name="编辑理想").click()
                page.get_by_role("textbox", name="理想名称").fill("持续阅读和思考")
                page.get_by_role("button", name="保存理想").click()

                page.get_by_role("link", name="为此理想新建年度目标").click()
                page.get_by_role("textbox", name="年度目标名称").fill("写出第一篇读书报告")
                page.get_by_role("textbox", name="达成标准").fill("用自己的话讲清一条论点")
                page.get_by_role("textbox", name="阶段成果").fill("完成了报告初稿")
                page.get_by_role("checkbox", name="年度目标已完成").check()
                page.get_by_role("button", name="保存年度目标").click()
                annual_goal = page.get_by_role("region", name="年度目标详情")
                expect(annual_goal.get_by_text("已完成", exact=True)).to_be_visible()
                expect(annual_goal.get_by_text("完成了报告初稿", exact=True)).to_be_visible()

                page.get_by_role("button", name="新建月目标", exact=True).click()
                page.get_by_role("textbox", name="月目标名称").fill("交付第一篇初稿")
                expect(page.get_by_label("计划月份")).to_have_value("2026-11")
                page.get_by_role("button", name="保存月目标").click()
                page.get_by_role("button", name="编辑月目标").click()
                page.get_by_role("textbox", name="月度回顾").fill("月底重新审读了论据")
                page.get_by_role("button", name="保存月目标").click()

                page.get_by_role("button", name="安排每日行动").click()
                page.get_by_role("textbox", name="行动名称").fill("检查论据")
                expect(page.get_by_label("执行日期")).to_have_value("2026-11-22")
                page.get_by_role("button", name="保存行动").click()
                page.get_by_role("button", name="更正行动").click()
                page.get_by_role("checkbox", name="行动已完成").check()
                page.get_by_role("button", name="保存行动").click()
                monthly_goal = page.get_by_role("article", name="月计划详情")
                expect(monthly_goal.get_by_text("已完成 1 / 1 项行动")).to_be_visible()
                goal_item = page.get_by_role("region", name="年度目标列表").get_by_role("link", name=re.compile("^写出第一篇读书报告"))
                expect(goal_item).to_contain_text("已完成")
                expect(annual_goal.get_by_text("未设置", exact=True)).to_be_visible()
                expect(annual_goal.get_by_role("progressbar", name="年度成果进度")).to_have_attribute("value", "1")
                month_item = annual_goal.get_by_role("region", name="月目标").get_by_role("link", name=re.compile("^交付第一篇初稿"))
                expect(month_item).to_contain_text("1/1 项行动")
                month_item.click()
                expect(monthly_goal.get_by_role("heading", name="交付第一篇初稿")).to_be_visible()

                year = page.get_by_role("spinbutton", name="计划年份")
                switch_year = page.get_by_role("button", name="切换年份")
                year.fill("2027")
                switch_year.click()
                expect(page.get_by_role("heading", name="2027 年目标")).to_be_visible()
                expect(page.get_by_text("本年还没有年度目标。", exact=True)).to_be_visible()
                page.get_by_role("button", name="新建年度目标", exact=True).click()
                page.get_by_role("textbox", name="年度目标名称").fill("写下一篇读书报告")
                page.get_by_role("combobox", name="关联理想").select_option(label="持续阅读和思考")
                page.get_by_role("button", name="保存年度目标").click()
                expect(page.get_by_role("heading", name="写下一篇读书报告", exact=True)).to_be_visible()

                year.fill("2026")
                switch_year.click()
                expect(page.get_by_role("heading", name="写出第一篇读书报告", exact=True)).to_be_visible()
                page.reload()
                expect(monthly_goal.get_by_text("月底重新审读了论据", exact=True)).to_be_visible()
                expect(monthly_goal.get_by_text("已完成 1 / 1 项行动")).to_be_visible()


                page.get_by_role("link", name="查看关联理想").click()
                expect(page.get_by_role("heading", name="持续阅读和思考")).to_be_visible()
                expect(page.get_by_role("link", name=re.compile("写出第一篇读书报告.*2026"))).to_be_visible()
                expect(page.get_by_role("link", name=re.compile("写下一篇读书报告.*2027"))).to_be_visible()
                self.assertEqual(external_requests, [])

    def test_goal_list_sits_beside_detail_on_desktop_and_reveals_detail_when_stacked(self):
        with TemporaryDirectory() as directory:
            server = create_server(
                "127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR,
                today=lambda: date(2026, 11, 22),
            )
            with serving(server) as origin, isolated_browser() as browser:
                page, external_requests = local_page(browser, origin, viewport={"width": 1440, "height": 900})
                for index in range(12):
                    response = page.request.post(f"{origin}/api/annual-goals", data={"year": 2026, "title": f"目标 {index + 1}"})
                    self.assertTrue(response.ok, response.text())

                page.goto(f"{origin}/#/annual-plan?year=2026")
                goals = page.get_by_role("region", name="年度目标列表")
                details = page.get_by_role("region", name="年度目标详情")
                expect(details.get_by_role("heading", name="目标 1", exact=True)).to_be_visible()
                list_box, detail_box = goals.bounding_box(), details.bounding_box()
                self.assertLessEqual(list_box["x"] + list_box["width"], detail_box["x"])
                self.assertAlmostEqual(list_box["y"], detail_box["y"], delta=1)

                goals.get_by_role("link", name=re.compile("^目标 12")).click()
                expect(details.get_by_role("heading", name="目标 12", exact=True)).to_be_visible()
                page.mouse.wheel(0, 400)
                expect(goals).to_be_in_viewport()

                # The new goal opens in a dialog over the page, so the chosen goal stays selected behind it.
                page.get_by_role("button", name="新建年度目标", exact=True).click()
                composer = page.get_by_role("dialog", name="新建年度目标")
                expect(composer.get_by_label("年度目标名称", exact=True)).to_be_focused()
                expect(goals.get_by_role("link", name=re.compile("^目标 12"))).to_have_attribute("aria-current", "true")

                phone, phone_requests = local_page(
                    browser, origin, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                )
                phone.goto(f"{origin}/#/annual-plan?year=2026")
                phone_goals = phone.get_by_role("region", name="年度目标列表")
                phone_details = phone.get_by_role("region", name="年度目标详情")
                expect(phone_details.get_by_role("heading", name="目标 1", exact=True)).to_be_visible()
                self.assertGreaterEqual(
                    phone_details.bounding_box()["y"],
                    phone_goals.bounding_box()["y"] + phone_goals.bounding_box()["height"],
                )
                expect(phone_details).not_to_be_in_viewport()
                phone_goals.get_by_role("link", name=re.compile("^目标 3")).tap()
                expect(phone_details.get_by_role("heading", name="目标 3", exact=True)).to_be_in_viewport()
                self.assertEqual(external_requests + phone_requests, [])
