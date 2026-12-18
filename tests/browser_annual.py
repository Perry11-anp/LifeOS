import re
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import add_record, isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"


class AnnualPlanBrowserTest(unittest.TestCase):
    """年度计划是页面化板块：年份在地址里，年度目标和月目标是两个数据库，每条都能整页打开。"""

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        server = create_server(
            "127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: date(2026, 11, 22),
        )
        self.origin = self.enterContext(serving(server))
        self.browser = self.enterContext(isolated_browser())
        self.page = self.open_page(viewport={"width": 1280, "height": 900})

    def open_page(self, **options):
        page, external = local_page(self.browser, self.origin, **options)
        errors = []
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(external + errors, []))
        return page

    def post(self, resource, **data):
        response = self.page.request.post(f"{self.origin}/api/{resource}", data=data)
        self.assertTrue(response.ok, response.text())
        return response.json()["id"]

    def progress(self, scope, label, completed, total):
        bar = scope.get_by_role("progressbar", name=label, exact=True)
        expect(bar).to_have_attribute("max", str(max(total, 1)))
        expect(bar).to_have_attribute("value", str(completed))

    def test_goal_of_another_year_is_edited_in_place_and_opened_from_its_dream(self):
        page = self.page
        dream = self.post("dreams", title="保留家庭记忆")
        page.goto(f"{self.origin}/#/annual-plan")
        expect(page.get_by_role("heading", name="2026 年")).to_be_visible()
        page.get_by_role("button", name="上一年").click()
        expect(page.get_by_role("heading", name="2025 年")).to_be_visible()
        expect(page.get_by_text("本年还没有年度目标。")).to_be_visible()

        peek = add_record(page, "年度目标", "年度目标", "整理相册")
        expect(page).to_have_url(re.compile(r"\?year=2025&peek=annual-goals:1$"))
        peek.get_by_label("优先级").fill("本季优先")
        peek.get_by_label("阶段成果").fill("已完成初选")
        peek.get_by_label("关联理想").select_option(label="保留家庭记忆")
        peek.get_by_label("年度目标已完成").check()
        self.progress(peek, "整理相册的年度成果进度", 1, 1)
        page.keyboard.press("Escape")
        expect(page.get_by_role("dialog")).to_have_count(0)
        self.progress(page, "年度目标完成进度", 1, 1)
        expect(page.get_by_role("region", name="年度目标").get_by_role("listitem")).to_contain_text("已完成")

        page.reload()
        expect(page.get_by_role("heading", name="2025 年")).to_be_visible()
        saved = page.request.get(f"{self.origin}/api/planning?year=2025").json()["annualGoals"]
        self.assertEqual(
            [(goal["year"], goal["dreamId"], goal["priority"], goal["progress"], goal["completed"]) for goal in saved],
            [(2025, dream, "本季优先", "已完成初选", True)],
        )

        page.goto(f"{self.origin}/#/annual-plan/1?year=2025")
        expect(page.get_by_role("heading", name="整理相册", level=1)).to_be_visible()
        expect(page.get_by_label("优先级")).to_have_value("本季优先")
        page.get_by_role("link", name="打开保留家庭记忆").click()
        expect(page.get_by_role("heading", name="保留家庭记忆", level=1)).to_be_visible()
        page.get_by_role("link", name="整理相册 2025 年 · 已完成").click()
        expect(page).to_have_url(re.compile(r"/annual-plan/1\?year=2025$"))
        expect(page.get_by_role("heading", name="整理相册", level=1)).to_be_visible()

        page.go_back()
        page.get_by_role("link", name="为此理想新建年度目标").click()
        title = page.get_by_role("textbox", name="年度目标名称")
        expect(title).to_be_focused()
        title.fill("整理旧照片")
        title.press("Enter")
        expect(page).to_have_url(re.compile(r"/annual-plan/2\?dream=1$"))
        expect(page.get_by_label("关联理想").locator("option:checked")).to_have_text("保留家庭记忆")
        choices = page.request.get(f"{self.origin}/api/planning").json()["annualChoices"]
        self.assertIn({"id": 2, "year": 2026, "title": "整理旧照片", "dreamId": dream, "completed": False}, choices)

    def test_goal_and_month_progress_follow_targets_and_linked_actions(self):
        page = self.page
        annual = self.post("annual-goals", year=2026, title="创作五首曲子", unit="首", target=5, achieved=2)
        other = self.post("annual-goals", year=2026, title="熟悉乐器", completed=True)
        self.post("annual-goals", year=2025, title="旧目标", completed=True)
        november = self.post("month-goals", annualGoalId=annual, month="2026-11", title="录制曲子")
        december = self.post("month-goals", annualGoalId=annual, month="2026-12", title="合奏")
        self.post("month-goals", annualGoalId=annual, month="2026-10", title="整理谱架")
        other_month = self.post("month-goals", annualGoalId=other, month="2026-11", title="调音")
        completed = self.post("actions", kind="plan", title="录制第一稿", monthGoalId=november, date="2026-11-22")
        self.assertTrue(page.request.patch(f"{self.origin}/api/actions/{completed}", data={"completed": True}).ok)
        self.post("actions", kind="plan", title="录制第二稿", monthGoalId=november, date="2026-12-02")
        self.post("actions", kind="plan", title="调整琴弦", monthGoalId=other_month, date="2026-11-22")
        self.post("actions", title="无关每日事项")
        skill = self.post("skills", name="钢琴")
        result = {"minutes": 20, "practicedOn": "2026-12-01"}
        scheduled = self.post("actions", kind="practice", title="按计划练习", skillId=skill, monthGoalId=december, date="2026-12-01")
        self.assertTrue(page.request.patch(f"{self.origin}/api/actions/{scheduled}", data={"result": result}).ok)
        self.post("actions", kind="practice", title="临时练习", skillId=skill, monthGoalId=december, result=result)

        page.goto(f"{self.origin}/#/annual-plan?year=2026")
        goals = page.get_by_role("region", name="年度目标")
        months = page.get_by_role("region", name="月目标")
        self.progress(page, "年度目标完成进度", 1, 2)
        self.progress(goals, "创作五首曲子的年度成果进度", 2, 5)
        expect(goals.get_by_role("listitem").filter(has_text="创作五首曲子")).to_contain_text("2/5 首")
        expect(goals.get_by_role("listitem").filter(has_text="熟悉乐器")).to_contain_text("已完成")
        expect(months.get_by_role("heading", level=3)).to_have_text([re.compile("^10 月"), re.compile("^11 月"), re.compile("^12 月")])

        months.get_by_role("link", name="录制曲子").click()
        month = page.get_by_role("dialog", name="录制曲子")
        self.progress(month, "录制曲子的每日行动进度", 1, 2)
        second = month.get_by_role("listitem").filter(has_text="录制第二稿")
        second.get_by_role("button", name="「录制第二稿」的更多操作").click()
        page.get_by_role("menuitem", name="编辑行动").click()
        month.get_by_role("checkbox", name="行动已完成").check()
        month.get_by_role("button", name="保存行动").click()
        self.progress(month, "录制曲子的每日行动进度", 2, 2)
        page.keyboard.press("Escape")

        goals.get_by_role("link", name="创作五首曲子").click()
        goal = page.get_by_role("dialog", name="创作五首曲子")
        self.progress(goal, "创作五首曲子的关联行动进度", 3, 3)
        expect(goal.get_by_role("link", name="录制曲子")).to_be_visible()
        achieved = goal.get_by_label("已达成", exact=True)
        achieved.fill("5")
        achieved.press("Enter")
        self.progress(goal, "创作五首曲子的年度成果进度", 5, 5)

        page.reload()
        self.progress(goal, "创作五首曲子的关联行动进度", 3, 3)
        expect(goal.get_by_label("已达成", exact=True)).to_have_value("5")
        goal.get_by_role("button", name="关闭预览").click()
        self.progress(page, "年度目标完成进度", 2, 2)
        goals.get_by_role("link", name="熟悉乐器").click()
        self.progress(page.get_by_role("dialog", name="熟悉乐器"), "熟悉乐器的关联行动进度", 0, 1)

    def test_month_actions_are_planned_linked_and_moved_with_the_month(self):
        page = self.page
        first = self.post("annual-goals", year=2026, title="演奏一首曲子")
        self.post("annual-goals", year=2026, title="练习音阶")
        month = self.post("month-goals", annualGoalId=first, month="2026-11", title="练指法")
        skill = self.post("skills", name="钢琴")
        practice = self.post("actions", kind="practice", title="节拍器慢练", date="2026-11-22", skillId=skill)
        daily = self.post("actions", title="检查琴谱")
        month_url = f"{self.origin}/#/annual-plan/month-goals/{month}?year=2026"
        page.goto(month_url)
        expect(page.get_by_role("heading", name="练指法", level=1)).to_be_visible()

        page.get_by_role("button", name="关联已有每日事项").click()
        page.get_by_role("combobox", name="已有每日事项").select_option(str(daily))
        page.get_by_role("button", name="保存事项关联").click()
        linked = page.get_by_role("listitem").filter(has_text="检查琴谱")
        linked.get_by_role("button", name="「检查琴谱」的更多操作").click()
        page.get_by_role("menuitem", name="解除事项关联").click()
        expect(linked).to_have_count(0)

        page.get_by_text("关联已有练习", exact=True).click()
        page.get_by_role("combobox", name="已有练习").select_option(str(practice))
        page.get_by_role("button", name="保存练习关联").click()
        self.progress(page, "练指法的每日行动进度", 0, 1)

        page.get_by_role("button", name="安排每日行动").click()
        expect(page.get_by_label("执行日期")).to_have_value("2026-11-22")
        page.get_by_label("行动名称").fill("准备谱架")
        page.get_by_role("button", name="保存行动").click()
        self.progress(page, "练指法的每日行动进度", 0, 2)
        page.get_by_role("button", name="「准备谱架」的更多操作").click()
        page.get_by_role("menuitem", name="删除行动").click()
        page.get_by_role("alertdialog").get_by_role("button", name="删除行动").click()
        expect(page.get_by_text("准备谱架")).to_have_count(0)
        self.progress(page, "练指法的每日行动进度", 0, 1)

        page.get_by_label("年度目标", exact=True).select_option(label="练习音阶")
        expect(page.get_by_role("link", name="打开练习音阶")).to_be_visible()
        page.get_by_label("月份", exact=True).select_option(label="12 月")
        expect(page.get_by_label("月份", exact=True)).to_have_value("2026-12")
        page.reload()
        expect(page.get_by_label("年度目标", exact=True).locator("option:checked")).to_have_text("练习音阶")
        expect(page.get_by_label("月份", exact=True).locator("option:checked")).to_have_text("12 月")

        page.get_by_role("link", name="查看练习", exact=True).click()
        page.get_by_role("button", name="更正练习信息").click()
        page.get_by_role("combobox", name="关联月目标（可选）").select_option(label="无关联")
        page.get_by_role("button", name="保存练习").click()
        expect(page.get_by_role("link", name="查看月目标", exact=True)).to_have_count(0)
        page.goto(month_url)
        self.progress(page, "练指法的每日行动进度", 0, 0)

        page.goto(f"{self.origin}/#/annual-plan/{first}?year=2026")
        page.get_by_role("link", name="新建月目标").click()
        title = page.get_by_role("textbox", name="月目标名称")
        expect(title).to_be_focused()
        title.fill("练第一段")
        title.press("Enter")
        expect(page.get_by_label("年度目标", exact=True).locator("option:checked")).to_have_text("演奏一首曲子")
        expect(page.get_by_label("月份", exact=True).locator("option:checked")).to_have_text("11 月")

    def test_phone_opens_goals_as_full_pages(self):
        for index in range(12):
            self.post("annual-goals", year=2026, title=f"目标 {index + 1}")
        phone = self.open_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        phone.goto(f"{self.origin}/#/annual-plan?year=2026")
        phone.get_by_role("link", name="目标 3", exact=True).tap()
        expect(phone).to_have_url(re.compile(r"/annual-plan/3\?year=2026$"))
        expect(phone.get_by_role("heading", name="目标 3", level=1)).to_be_visible()
        expect(phone.get_by_role("dialog")).to_have_count(0)
        phone.go_back()
        expect(phone.get_by_role("link", name="目标 12", exact=True)).to_be_visible()
