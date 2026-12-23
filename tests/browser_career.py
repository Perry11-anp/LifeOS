import unittest

from playwright.sync_api import expect

from e2e_support import BrowserTest, choose, pick_date


class CareerBrowserTest(BrowserTest):
    def progress(self, value, maximum):
        self.expect_progress(self.page.get_by_role("progressbar", name="项目任务进度"), value, maximum)

    def test_project_progress_counts_todos_and_current_and_past_steps(self):
        page = self.page
        day = str(self.today)
        project = self.create("career-projects", name="报告", status="active", nextStep="更新目录", actionDate=day)
        self.create("career-projects", name="资料库", status="completed")
        self.create("career-todos", projectId=project, title="整理图表")
        self.go(f"/career?project={project}")
        stages = self.region("项目")
        expect(stages.get_by_role("region", name="进行中")).to_contain_text("报告")
        expect(stages.get_by_role("region", name="已完成")).to_contain_text("资料库")
        self.progress(0, 2)
        page.get_by_role("checkbox", name="为「整理图表」标记完成").click()
        self.progress(1, 2)
        expect(page.get_by_role("checkbox", name="将「整理图表」恢复为待完成")).to_be_checked()
        page.get_by_role("checkbox", name="为「更新目录」标记完成").click()
        self.progress(2, 2)

        # The next step follows the one that is done, which stays in the project.
        steps = self.region("下一步")
        self.menu(self.button("安排下一步", steps), "安排下一步")
        form = self.dialog("安排下一步")
        form.get_by_label("事项名称").fill("提交审稿")
        form.get_by_role("button", name="执行日期").click()
        self.button("明天").click()
        self.submit(form, "保存事项")
        self.progress(2, 3)
        expect(steps.get_by_role("listitem").filter(has_text="提交审稿")).to_contain_text("11月23日")
        expect(steps.get_by_role("checkbox", name="将「更新目录」恢复为待完成")).to_be_checked()
        page.reload()
        self.progress(2, 3)

        # The daily plan can hand a step to another project.
        self.navigate("首页总览")
        self.button("编辑「更新目录」").click()
        form = self.dialog("编辑事项")
        choose(form, "事项来源", "资料库")
        self.submit(form, "保存事项")
        self.row("更新目录").get_by_role("link", name="查看来源：事业发展 · 项目").click()
        expect(self.region("资料库")).to_be_visible()
        self.progress(1, 1)
        self.go(f"/career?project={project}")
        self.progress(1, 2)

    def test_deletions_confirm_and_keep_planned_actions(self):
        page = self.page
        day = str(self.today)
        project = self.create("career-projects", name="报告", nextStep="更新目录", actionDate=day)
        self.create("career-todos", projectId=project, title="整理图表")
        contact = self.create("career-contacts", name="顾敏", nextDate=day)
        self.create("career-communications", contactId=contact, date=day, notes="分享资料")
        self.go(f"/career?project={project}")

        todo = self.row("整理图表")
        self.button("删除「整理图表」").click()
        self.button("取消", self.dialog("删除「整理图表」？")).click()
        expect(todo).to_be_visible()
        self.delete(self.button("删除「整理图表」"), "整理图表")
        expect(todo).to_have_count(0)
        self.delete(self.button("删除「报告」"), "报告")
        expect(page.get_by_role("link", name="报告", exact=True)).to_have_count(0)

        page.get_by_role("link", name="顾敏", exact=True).click()
        self.delete(self.button("删除「11月22日的沟通」"), "11月22日的沟通")
        expect(page.get_by_text("分享资料", exact=True)).to_have_count(0)
        self.delete(self.button("删除「顾敏」"), "顾敏")
        page.reload()
        expect(page.get_by_text("暂无联系人", exact=True)).to_be_visible()
        expect(page.get_by_text("暂无项目", exact=True)).to_be_visible()

        self.navigate("首页总览")
        for title in ("更新目录", "联系顾敏"):
            expect(self.row(title)).to_contain_text("临时事项")
            expect(self.row(title).get_by_role("link")).to_have_count(0)

    def test_todos_and_talks_change_parent_from_either_side(self):
        page = self.page
        report = self.create("career-projects", name="报告")
        library = self.create("career-projects", name="资料库")
        self.create("career-todos", projectId=report, title="整理图表")
        self.go(f"/career?project={library}")
        self.button("移入现有 To Do").click()
        self.dialog("移入现有 To Do").get_by_role("button", name="整理图表").click()
        page.get_by_role("checkbox", name="为「整理图表」标记完成").click()
        done = page.get_by_role("checkbox", name="将「整理图表」恢复为待完成")
        expect(done).to_be_checked()
        self.button("编辑「整理图表」").click()
        form = self.dialog("编辑 To Do")
        choose(form, "To Do 所属项目", "报告")
        self.submit(form, "保存 To Do")
        expect(self.region("报告")).to_be_visible()
        page.reload()
        expect(done).to_be_checked()

        gu = self.create("career-contacts", name="顾敏")
        xie = self.create("career-contacts", name="谢明")
        self.create("career-communications", contactId=gu, date=str(self.today), notes="分享资料")
        self.go(f"/career?contact={xie}")
        page.reload()
        talks = self.region("沟通历史")
        self.menu(self.button("记录沟通", talks), "移入现有沟通")
        self.dialog("移入现有沟通").get_by_role("button", name="分享资料").click()
        expect(talks.get_by_text("分享资料", exact=True)).to_be_visible()
        self.button("更正沟通「11月22日的沟通」").click()
        form = self.dialog("更正沟通")
        choose(form, "沟通所属联系人", "顾敏")
        self.submit(form, "保存沟通")
        expect(self.region("顾敏")).to_be_visible()
        page.reload()
        expect(talks.get_by_text("分享资料", exact=True)).to_be_visible()

    def test_a_choice_in_the_page_shows_at_once_and_goes_back_when_saving_fails(self):
        page = self.page
        project = self.create("career-projects", name="报告", status="planned")
        self.create("career-todos", projectId=project, title="整理图表")
        self.go(f"/career?project={project}")
        planned, active = (page.get_by_role("radio", name=name) for name in ("待开始", "进行中"))
        todo = page.get_by_role("checkbox", name="为「整理图表」标记完成")
        waiting = []
        for resource, control in (("career-projects", active), ("career-todos", todo)):
            page.route(f"{self.origin}/api/{resource}/*", lambda route: waiting.append(route))
            control.click()
            expect(control).to_be_checked()
            page.wait_for_timeout(100)
            waiting.pop().fulfill(status=500, json={"error": "暂时无法保存"})
            expect(control).not_to_be_checked()
            expect(self.toast("暂时无法保存").last).to_be_visible()
        expect(planned).to_be_checked()

    def test_a04_project_and_contact_follow_up_from_home(self):
        page = self.page
        self.go("/")
        self.navigate("事业发展")
        self.button("新建项目").first.click()
        form = self.dialog("新建项目")
        form.get_by_label("项目名称").fill("交付研究报告")
        form.get_by_label("交付成果").fill("可评审初稿")
        pick_date(form, "截止日期", self.today)
        form.get_by_label("下一步", exact=False).first.fill("核对图表")
        self.submit(form, "保存项目")
        project = self.region("交付研究报告")
        expect(project).to_contain_text("可评审初稿")

        # The stage changes in place, and an undated step gets its day with one tap.
        project.get_by_role("radio", name="进行中").check()
        expect(self.region("项目").get_by_role("region", name="进行中")).to_contain_text("11月22日截止")
        self.button("安排日期").click()
        self.button("今天").click()
        expect(page.get_by_role("checkbox", name="为「核对图表」标记完成")).to_be_visible()

        draft = page.get_by_role("textbox", name="To Do 名称")
        for title in ("拟定章节", "邀请评审"):
            draft.fill(title)
            draft.press("Enter")
            expect(self.row(title)).to_be_visible()
            expect(draft).to_have_value("")
        self.progress(0, 3)
        page.get_by_role("checkbox", name="为「拟定章节」标记完成").click()
        self.progress(1, 3)
        page.reload()
        self.progress(1, 3)
        page.get_by_role("checkbox", name="将「拟定章节」恢复为待完成").click()
        self.progress(0, 3)

        self.button("新建联系人").first.click()
        form = self.dialog("新建联系人")
        form.get_by_label("联系人姓名").fill("周宁")
        form.get_by_label("认识背景").fill("读书会认识")
        form.get_by_label("联系频率（天）").fill("14")
        self.submit(form, "保存联系人")
        self.button("记录沟通", self.region("周宁")).click()
        form = self.dialog("记录沟通")
        form.get_by_label("沟通要点").fill("约好看初稿")
        pick_date(form, "沟通日期", "2026-11-18")
        pick_date(form, "下次跟进日期", self.today)
        self.submit(form, "保存沟通")
        expect(self.region("沟通历史")).to_contain_text("约好看初稿")

        self.navigate("首页总览")
        expect(self.row("核对图表")).to_have_count(1)
        expect(self.row("联系周宁")).to_have_count(1)
        self.row("联系周宁").get_by_role("link", name="查看来源：事业发展 · 人脉").click()
        expect(self.region("周宁")).to_be_visible()

        # Recording the talk completes the follow-up and plans the next one by the usual interval.
        self.button("记录沟通", self.region("周宁")).click()
        form = self.dialog("记录沟通")
        form.get_by_label("沟通要点").fill("确认收到初稿")
        expect(form.get_by_role("checkbox", name="同时完成跟进「联系周宁」（11月22日）")).to_be_checked()
        form.get_by_role("button", name="下次跟进日期").click()
        self.button("14 天后").click()
        expect(form.get_by_role("button", name="下次跟进日期")).to_have_accessible_name("下次跟进日期 · 可选 12月6日")
        self.submit(form, "保存沟通")
        follow_ups = self.region("跟进事项")
        expect(follow_ups.get_by_role("checkbox", name="将「联系周宁」恢复为待完成")).to_be_checked()
        expect(follow_ups.get_by_role("checkbox", name="为「联系周宁」标记完成")).not_to_be_checked()
        self.navigate("首页总览")
        expect(page.get_by_role("checkbox", name="将「联系周宁」恢复为待完成")).to_be_checked()
        pick_date(page, "查看日期", "2026-12-06")
        expect(page.get_by_role("checkbox", name="为「联系周宁」标记完成")).not_to_be_checked()


if __name__ == "__main__":
    unittest.main()
