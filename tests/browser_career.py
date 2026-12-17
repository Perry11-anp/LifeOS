from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = "2026-11-22"


class CareerBrowserTest(unittest.TestCase):
    def test_project_progress_counts_linked_todos_and_current_and_historical_actions(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC,
                               today=lambda: date.fromisoformat(TODAY))
        with serving(server) as origin, isolated_browser() as browser:
            page, _ = local_page(browser, origin)

            def create(endpoint, values):
                response = page.request.post(f"{origin}/api/{endpoint}", data=values)
                self.assertTrue(response.ok, response.text())
                return response.json()["id"]

            project = create("career-projects", {
                "name": "报告", "status": "active", "nextStep": "更新目录", "actionDate": TODAY,
            })
            create("career-projects", {"name": "资料库", "status": "completed", "nextStep": "未排期的想法"})
            create("career-todos", {"projectId": project, "title": "整理图表"})
            page.goto(f"{origin}/#/career?project={project}")
            overall = page.get_by_role("progressbar", name="项目阶段完成进度")
            board = page.get_by_role("progressbar", name="报告的任务进度")
            details = page.get_by_role("progressbar", name="项目任务进度", exact=True)
            expect(overall).to_have_attribute("max", "2")
            expect(overall).to_have_attribute("value", "1")
            expect(board).to_have_attribute("max", "2")
            expect(board).to_have_attribute("value", "0")
            expect(details).to_have_attribute("max", "2")
            expect(page.get_by_role("progressbar", name="资料库的任务进度")).to_have_attribute(
                "aria-valuetext", "暂无 To Do 或每日行动",
            )

            page.get_by_role("checkbox", name="整理图表").click()
            expect(board).to_have_attribute("value", "1")
            expect(details).to_have_attribute("value", "1")
            page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
            page.get_by_role("checkbox", name="为「更新目录」标记完成").click()
            old_action = page.get_by_role("listitem").filter(has_text="更新目录")
            expect(old_action.get_by_role("checkbox")).to_be_checked()
            old_action.get_by_role("link", name="查看来源").click()
            expect(board).to_have_attribute("value", "2")
            expect(overall).to_have_attribute("value", "1")

            page.get_by_role("button", name="编辑项目").click()
            page.get_by_label("下一步", exact=True).fill("提交审稿")
            page.get_by_label("下一步执行日期").fill("2026-11-23")
            page.get_by_role("button", name="保存项目").click()
            expect(board).to_have_attribute("max", "3")
            expect(details).to_have_attribute("value", "2")
            history = page.get_by_role("region", name="其他每日行动")
            expect(history).to_contain_text("更新目录")
            expect(history).to_contain_text("已完成")
            page.reload()
            expect(board).to_have_attribute("max", "3")
            expect(details).to_have_attribute("value", "2")

            page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
            old_action.get_by_role("button", name="设置关联").click()
            old_action.get_by_role("combobox", name="事项来源").select_option(label="资料库")
            old_action.get_by_role("button", name="保存事项关联").click()
            old_action.get_by_role("link", name="查看来源").click()
            expect(page.get_by_role("progressbar", name="资料库的任务进度")).to_have_attribute("value", "1")
            expect(board).to_have_attribute("max", "2")
            expect(board).to_have_attribute("value", "1")
            expect(overall).to_have_attribute("value", "1")

    def test_career_deletions_confirm_and_persist_across_reload(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC,
                               today=lambda: date.fromisoformat(TODAY))
        with serving(server) as origin, isolated_browser() as browser:
            page, _ = local_page(browser, origin)

            def create(endpoint, values):
                response = page.request.post(f"{origin}/api/{endpoint}", data=values)
                self.assertTrue(response.ok, response.text())
                return response.json()["id"]

            project = create("career-projects", {"name": "报告", "nextStep": "更新目录", "actionDate": TODAY})
            create("career-todos", {"projectId": project, "title": "整理图表"})
            contact = create("career-contacts", {"name": "顾敏", "nextDate": TODAY})
            create("career-communications", {"contactId": contact, "date": TODAY, "notes": "分享资料"})

            page.goto(f"{origin}/#/career?project={project}")
            page.get_by_role("button", name="删除 To Do", exact=True).click()
            page.get_by_role("alertdialog").get_by_role("button", name="取消", exact=True).click()
            expect(page.get_by_role("checkbox", name="整理图表")).to_be_visible()
            page.get_by_role("button", name="删除 To Do", exact=True).click()
            page.get_by_role("alertdialog").get_by_role("button", name="删除 To Do", exact=True).click()
            expect(page.get_by_role("checkbox", name="整理图表")).to_have_count(0)
            page.get_by_role("button", name="删除项目", exact=True).click()
            page.get_by_role("alertdialog").get_by_role("button", name="删除项目", exact=True).click()
            expect(page.get_by_role("link", name="报告", exact=True)).to_have_count(0)

            page.get_by_role("link", name="顾敏").click()
            page.get_by_role("button", name="删除沟通", exact=True).click()
            page.get_by_role("alertdialog").get_by_role("button", name="删除沟通", exact=True).click()
            expect(page.get_by_text("分享资料", exact=True)).to_have_count(0)
            page.get_by_role("button", name="删除联系人", exact=True).click()
            page.get_by_role("alertdialog").get_by_role("button", name="删除联系人", exact=True).click()
            expect(page.get_by_role("link", name="顾敏")).to_have_count(0)
            page.reload()
            expect(page.get_by_text("暂无联系人", exact=True)).to_be_visible()
            expect(page.get_by_role("link", name="报告", exact=True)).to_have_count(0)

            page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
            for title in ("更新目录", "联系顾敏"):
                row = page.get_by_role("listitem").filter(has_text=title)
                expect(row.get_by_role("checkbox")).to_be_visible()
                expect(row.get_by_role("link", name="查看来源")).to_have_count(0)

    def test_todo_and_communication_can_change_parent_from_either_form(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC,
                               today=lambda: date.fromisoformat(TODAY))
        with serving(server) as origin, isolated_browser() as browser:
            page, _ = local_page(browser, origin)

            def create(endpoint, values):
                response = page.request.post(f"{origin}/api/{endpoint}", data=values)
                self.assertTrue(response.ok, response.text())
                return response.json()["id"]

            original = create("career-projects", {"name": "报告"})
            destination = create("career-projects", {"name": "资料库"})
            create("career-todos", {"projectId": original, "title": "整理图表"})
            page.goto(f"{origin}/#/career?project={destination}")
            page.get_by_label("其他项目的 To Do").select_option(label="整理图表 · 报告")
            page.get_by_role("button", name="移入现有 To Do").click()
            todo = page.get_by_role("checkbox", name="整理图表")
            expect(todo).to_be_visible()
            todo.click()
            expect(todo).to_be_checked()
            page.get_by_role("button", name="编辑 To Do：整理图表").click()
            page.get_by_label("To Do 所属项目").select_option(label="报告")
            page.get_by_role("button", name="保存 To Do").click()
            expect(page.get_by_role("heading", name="报告", exact=True)).to_be_visible()
            page.reload()
            expect(todo).to_be_checked()

            original = create("career-contacts", {"name": "顾敏"})
            destination = create("career-contacts", {"name": "谢明"})
            create("career-communications", {"contactId": original, "date": TODAY, "notes": "分享资料"})
            page.goto(f"{origin}/#/career?contact={destination}")
            page.reload()
            page.get_by_label("其他联系人的独立沟通").select_option(label=f"{TODAY} · 顾敏 · 分享资料")
            page.get_by_role("button", name="移入现有沟通").click()
            expect(page.get_by_text("分享资料", exact=True)).to_be_visible()
            page.get_by_role("button", name="更正沟通").click()
            page.get_by_label("沟通所属联系人").select_option(label="顾敏")
            page.get_by_role("button", name="保存沟通").click()
            expect(page.get_by_role("heading", name="顾敏", exact=True)).to_be_visible()
            page.reload()
            expect(page.get_by_text("分享资料", exact=True)).to_be_visible()

    def test_a04_project_board_and_contact_followup_from_home(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC,
                               today=lambda: date.fromisoformat(TODAY))
        with serving(server) as origin, isolated_browser() as browser:
            page, external = local_page(browser, origin)
            page.goto(origin)
            nav = page.get_by_role("navigation")
            nav.get_by_role("link", name="事业发展").click()
            page.get_by_role("button", name="新建项目").click()
            page.get_by_label("项目名称").fill("交付研究报告")
            page.get_by_label("交付成果").fill("可评审初稿")
            page.get_by_label("截止日期").fill(TODAY)
            page.get_by_label("下一步", exact=True).fill("核对图表")
            page.get_by_role("button", name="保存项目").click()
            expect(page.get_by_role("region", name="待开始")).to_contain_text("可评审初稿")
            page.get_by_role("button", name="编辑项目").click()
            page.get_by_role("combobox", name="项目阶段").select_option("active")
            page.get_by_label("下一步执行日期").fill(TODAY)
            page.get_by_role("button", name="保存项目").click()
            active = page.get_by_role("region", name="进行中")
            expect(active).to_contain_text("可评审初稿")
            expect(active).to_contain_text(f"截止 {TODAY}")

            todos = page.get_by_role("region", name="项目 To Do")
            for title in ("拟定章节", "邀请评审"):
                todos.get_by_label("To Do 名称").fill(title)
                todos.get_by_role("button", name="添加 To Do").click()
                expect(todos.get_by_role("checkbox", name=title)).to_be_visible()
            progress = active.get_by_role("progressbar", name="交付研究报告的任务进度")
            expect(progress).to_have_attribute("max", "3")
            expect(progress).to_have_attribute("value", "0")
            todos.get_by_role("checkbox", name="拟定章节").click()
            expect(progress).to_have_attribute("value", "1")
            page.reload()
            expect(todos.get_by_role("checkbox", name="拟定章节")).to_be_checked()
            expect(todos.get_by_role("checkbox", name="邀请评审")).not_to_be_checked()
            expect(progress).to_have_attribute("value", "1")
            todos.get_by_role("checkbox", name="拟定章节").click()
            expect(progress).to_have_attribute("value", "0")

            page.get_by_role("button", name="新建联系人").click()
            page.get_by_label("联系人姓名").fill("周宁")
            page.get_by_label("认识背景").fill("读书会认识")
            page.get_by_label("联系频率（天）").fill("14")
            page.get_by_role("button", name="保存联系人").click()
            record = page.get_by_role("button", name="记录沟通")
            # The filled main action keeps white text on blue rather than the plain buttons' gray.
            expect(record).to_have_css("color", "rgb(255, 255, 255)")
            record.click()
            page.get_by_label("沟通日期").fill("2026-11-18")
            page.get_by_label("沟通要点").fill("约好看初稿")
            page.get_by_label("安排下次跟进").fill(TODAY)
            page.get_by_role("button", name="保存沟通").click()
            expect(page.get_by_text("约好看初稿")).to_be_visible()
            followup_progress = page.get_by_role("progressbar", name="跟进事项进度")
            expect(followup_progress).to_have_attribute("max", "1")
            expect(followup_progress).to_have_attribute("value", "0")
            nav.get_by_role("link", name="首页总览").click()
            daily = page.get_by_role("region", name="今日事项", exact=True)
            expect(daily.get_by_text("核对图表", exact=True)).to_have_count(1)
            expect(page.get_by_text("交付研究报告", exact=True)).to_have_count(0)
            followup = page.get_by_role("listitem").filter(has_text="联系周宁")
            expect(followup).to_have_count(1)
            followup.get_by_role("link", name="查看来源").click()
            expect(page.get_by_role("heading", name="周宁")).to_be_visible()
            expect(page.get_by_text("约好看初稿")).to_be_visible()
            page.get_by_role("button", name="记录沟通").click()
            page.get_by_label("沟通要点").fill("确认收到初稿")
            page.get_by_role("button", name="按频率填写下次日期").click()
            expect(page.get_by_label("安排下次跟进")).to_have_value("2026-12-06")
            page.get_by_role("button", name="保存沟通").click()
            expect(page.get_by_text("确认收到初稿")).to_be_visible()
            expect(followup_progress).to_have_attribute("max", "2")
            expect(followup_progress).to_have_attribute("value", "1")
            nav.get_by_role("link", name="首页总览").click()
            expect(page.get_by_role("checkbox", name="将「联系周宁」恢复为待完成")).to_be_checked()
            page.get_by_label("查看日期").fill("2026-12-06")
            expect(page.get_by_role("checkbox", name="为「联系周宁」标记完成")).not_to_be_checked()
            self.assertEqual(external, [])
