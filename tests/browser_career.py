import re
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import add_record, isolated_browser, local_page, serving


STATIC = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TODAY = "2026-11-22"


class CareerBrowserTest(unittest.TestCase):
    """事业发展是页面化板块：项目和人脉是两个数据库，项目的 To Do 与每日行动、联系人的沟通都在各自页面里。"""

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC,
                               today=lambda: date.fromisoformat(TODAY))
        self.origin = self.enterContext(serving(server))
        browser = self.enterContext(isolated_browser())
        self.page, external = local_page(browser, self.origin, viewport={"width": 1280, "height": 900})
        errors = []
        self.page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(external + errors, []))

    def post(self, resource, **data):
        response = self.page.request.post(f"{self.origin}/api/{resource}", data=data)
        self.assertTrue(response.ok, response.text())
        return response.json()["id"]

    def progress(self, scope, label, completed, total):
        bar = scope.get_by_role("progressbar", name=label, exact=True)
        expect(bar).to_have_attribute("max", str(max(total, 1)))
        expect(bar).to_have_attribute("value", str(completed))

    def menu(self, scope, name, item):
        scope.get_by_role("button", name=f"「{name}」的更多操作").click()
        self.page.get_by_role("menuitem", name=item).click()

    def test_project_progress_counts_todos_and_current_and_past_actions(self):
        page = self.page
        project = self.post("career-projects", name="报告", status="active", nextStep="更新目录", actionDate=TODAY)
        self.post("career-projects", name="资料库", status="completed", nextStep="未排期的想法")
        self.post("career-todos", projectId=project, title="整理图表")
        page.goto(f"{self.origin}/#/career")
        board = page.get_by_role("region", name="项目")
        self.progress(board, "报告的任务进度", 0, 2)
        expect(board.get_by_role("progressbar", name="资料库的任务进度")).to_have_attribute(
            "aria-valuetext", "已完成 0 / 0 项任务",
        )

        page.goto(f"{self.origin}/#/career/{project}")
        page.get_by_role("checkbox", name="整理图表").click()
        self.progress(page, "报告的任务进度", 1, 2)
        page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
        page.get_by_role("checkbox", name="为「更新目录」标记完成").click()
        old_action = page.get_by_role("listitem").filter(has_text="更新目录")
        expect(old_action.get_by_role("checkbox")).to_be_checked()
        old_action.get_by_role("link", name="查看来源").click()
        expect(page.get_by_role("heading", name="报告", level=1)).to_be_visible()
        self.progress(page, "报告的任务进度", 2, 2)

        page.get_by_label("下一步", exact=True).fill("提交审稿")
        page.get_by_label("下一步", exact=True).press("Enter")
        page.get_by_label("下一步日期").fill("2026-11-23")
        page.get_by_label("下一步日期").press("Enter")
        tasks = page.get_by_role("list").filter(has=page.get_by_role("checkbox", name="提交审稿"))
        expect(tasks.get_by_role("listitem").filter(has_text="更新目录")).to_contain_text(f"{TODAY} · 每日行动")
        expect(tasks.get_by_role("listitem").filter(has_text="提交审稿")).to_contain_text("2026-11-23 · 下一步")
        self.progress(page, "报告的任务进度", 2, 3)
        page.reload()
        self.progress(page, "报告的任务进度", 2, 3)

        page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
        old_action.get_by_role("button", name="设置关联").click()
        old_action.get_by_role("combobox", name="事项来源").select_option(label="资料库")
        old_action.get_by_role("button", name="保存事项关联").click()
        old_action.get_by_role("link", name="查看来源").click()
        self.progress(page, "资料库的任务进度", 1, 1)
        page.get_by_role("link", name="事业发展", exact=True).first.click()
        self.progress(board, "报告的任务进度", 1, 2)

    def test_deletions_confirm_and_leave_scheduled_actions_on_home(self):
        page = self.page
        project = self.post("career-projects", name="报告", nextStep="更新目录", actionDate=TODAY)
        self.post("career-todos", projectId=project, title="整理图表")
        contact = self.post("career-contacts", name="顾敏", nextDate=TODAY)
        self.post("career-communications", contactId=contact, date=TODAY, notes="分享资料")

        page.goto(f"{self.origin}/#/career/{project}")
        self.menu(page, "整理图表", "删除 To Do")
        page.get_by_role("alertdialog").get_by_role("button", name="取消", exact=True).click()
        expect(page.get_by_role("checkbox", name="整理图表")).to_be_visible()
        self.menu(page, "整理图表", "删除 To Do")
        page.get_by_role("alertdialog").get_by_role("button", name="删除 To Do", exact=True).click()
        expect(page.get_by_role("checkbox", name="整理图表")).to_have_count(0)
        page.get_by_role("button", name="更多操作", exact=True).click()
        page.get_by_role("menuitem", name="删除项目").click()
        page.get_by_role("alertdialog").get_by_role("button", name="删除项目", exact=True).click()
        expect(page).to_have_url(re.compile(r"/career$"))

        page.goto(f"{self.origin}/#/career/career-contacts/{contact}")
        page.get_by_role("button", name=f"{TODAY} 沟通的更多操作").click()
        page.get_by_role("menuitem", name="删除沟通").click()
        page.get_by_role("alertdialog").get_by_role("button", name="删除沟通", exact=True).click()
        expect(page.get_by_text("分享资料", exact=True)).to_have_count(0)
        expect(page.get_by_text("还没有沟通记录。")).to_be_visible()
        page.get_by_role("button", name="更多操作", exact=True).click()
        page.get_by_role("menuitem", name="删除联系人").click()
        page.get_by_role("alertdialog").get_by_role("button", name="删除联系人", exact=True).click()
        page.reload()
        expect(page.get_by_role("region", name="人脉").get_by_role("link", name="顾敏")).to_have_count(0)
        expect(page.get_by_role("region", name="项目").get_by_role("link", name="报告")).to_have_count(0)

        page.get_by_role("navigation").get_by_role("link", name="首页总览").click()
        for title in ("更新目录", "联系顾敏"):
            row = page.get_by_role("listitem").filter(has_text=title)
            expect(row.get_by_role("checkbox")).to_be_visible()
            expect(row.get_by_role("link", name="查看来源")).to_have_count(0)

    def test_todos_are_renamed_and_moved_in_and_conversations_corrected(self):
        page = self.page
        original = self.post("career-projects", name="报告")
        destination = self.post("career-projects", name="资料库")
        self.post("career-todos", projectId=original, title="整理图表")
        page.goto(f"{self.origin}/#/career/{destination}")
        page.get_by_label("其他项目的 To Do").select_option(label="整理图表 · 报告")
        page.get_by_role("button", name="移入现有 To Do").click()
        todo = page.get_by_role("checkbox", name="整理图表")
        todo.click()
        expect(todo).to_be_checked()
        name = page.get_by_role("textbox", name="To Do 名称：整理图表")
        name.fill("整理全部图表")
        name.press("Enter")
        renamed = page.get_by_role("checkbox", name="整理全部图表")
        expect(renamed).to_be_checked()
        page.reload()
        expect(renamed).to_be_checked()
        expect(page.get_by_label("其他项目的 To Do")).to_have_count(0)

        original = self.post("career-contacts", name="顾敏")
        destination = self.post("career-contacts", name="谢明")
        self.post("career-communications", contactId=original, date=TODAY, notes="分享资料")
        page.goto(f"{self.origin}/#/career/career-contacts/{destination}")
        page.get_by_label("其他联系人的独立沟通").select_option(label=f"{TODAY} · 顾敏 · 分享资料")
        page.get_by_role("button", name="移入现有沟通").click()
        expect(page.get_by_text("分享资料", exact=True)).to_be_visible()
        page.get_by_role("button", name=f"{TODAY} 沟通的更多操作").click()
        page.get_by_role("menuitem", name="更正沟通").click()
        expect(page.get_by_label("安排下次跟进")).to_have_count(0)
        page.get_by_label("沟通日期").fill("2026-11-20")
        page.get_by_label("沟通要点").fill("分享了资料清单")
        page.get_by_role("button", name="保存沟通").click()
        expect(page.get_by_role("time").filter(has_text="2026-11-20")).to_be_visible()
        page.reload()
        expect(page.get_by_text("分享了资料清单", exact=True)).to_be_visible()

    def test_new_project_and_contact_followup_from_home(self):
        page = self.page
        page.goto(self.origin)
        nav = page.get_by_role("navigation")
        nav.get_by_role("link", name="事业发展").click()
        peek = add_record(page, "项目", "项目", "交付研究报告")
        peek.get_by_label("交付成果").fill("可评审初稿")
        peek.get_by_label("下一步", exact=True).fill("核对图表")
        peek.get_by_label("下一步", exact=True).press("Enter")
        peek.get_by_label("阶段").select_option(label="进行中")
        peek.get_by_label("下一步日期").fill(TODAY)
        peek.get_by_label("下一步日期").press("Enter")
        for title in ("拟定章节", "邀请评审"):
            peek.get_by_role("textbox", name="To Do 名称", exact=True).fill(title)
            peek.get_by_role("button", name="添加 To Do").click()
            expect(peek.get_by_role("checkbox", name=title)).to_be_visible()
        self.progress(peek, "交付研究报告的任务进度", 0, 3)
        peek.get_by_role("checkbox", name="拟定章节").click()
        self.progress(peek, "交付研究报告的任务进度", 1, 3)
        page.get_by_role("button", name="关闭预览").click()
        board = page.get_by_role("region", name="项目")
        expect(board.get_by_role("heading", name="进行中 1 个项目")).to_be_visible()
        card = board.get_by_role("listitem").filter(has_text="交付研究报告")
        expect(card).to_contain_text("可评审初稿")
        self.progress(card, "交付研究报告的任务进度", 1, 3)

        peek = add_record(page, "人脉", "联系人", "周宁")
        peek.get_by_label("认识背景").fill("读书会认识")
        peek.get_by_label("联系频率（天）").fill("14")
        peek.get_by_label("联系频率（天）").press("Enter")
        record = peek.get_by_role("button", name="记录沟通")
        # The filled main action keeps white text on blue rather than the plain buttons' gray.
        expect(record).to_have_css("color", "rgb(255, 255, 255)")
        record.click()
        peek.get_by_label("沟通日期").fill("2026-11-18")
        peek.get_by_label("沟通要点").fill("约好看初稿")
        peek.get_by_label("安排下次跟进").fill(TODAY)
        peek.get_by_role("button", name="保存沟通").click()
        expect(peek.get_by_text("约好看初稿")).to_be_visible()
        self.progress(peek, "周宁的跟进进度", 0, 1)
        page.get_by_role("button", name="关闭预览").click()

        nav.get_by_role("link", name="首页总览").click()
        daily = page.get_by_role("region", name="今日事项", exact=True)
        expect(daily.get_by_text("核对图表", exact=True)).to_have_count(1)
        followup = page.get_by_role("listitem").filter(has_text="联系周宁")
        followup.get_by_role("link", name="查看来源").click()
        expect(page.get_by_role("heading", name="周宁", level=1)).to_be_visible()
        page.get_by_role("button", name="记录沟通").click()
        expect(page.get_by_text("保存时将完成所关联的跟进事项。")).to_be_visible()
        page.get_by_label("沟通要点").fill("确认收到初稿")
        page.get_by_role("button", name="按频率填写下次日期").click()
        expect(page.get_by_label("安排下次跟进")).to_have_value("2026-12-06")
        page.get_by_role("button", name="保存沟通").click()
        expect(page.get_by_text("确认收到初稿")).to_be_visible()
        self.progress(page, "周宁的跟进进度", 1, 2)
        expect(page.get_by_label("下次跟进", exact=True)).to_have_value("2026-12-06")
        nav.get_by_role("link", name="首页总览").click()
        expect(page.get_by_role("checkbox", name="将「联系周宁」恢复为待完成")).to_be_checked()
        page.get_by_label("查看日期").fill("2026-12-06")
        expect(page.get_by_role("checkbox", name="为「联系周宁」标记完成")).not_to_be_checked()


if __name__ == "__main__":
    unittest.main()
