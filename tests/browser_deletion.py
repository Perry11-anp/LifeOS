import re
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from playwright.sync_api import expect

from backend.server import create_server
from e2e_support import isolated_browser, local_page, serving


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"


class PlanningDeletionBrowserTest(unittest.TestCase):
    def test_cancel_then_delete_planning_records_and_reopen(self):
        with TemporaryDirectory() as directory:
            server = create_server("127.0.0.1", 0, data_dir=Path(directory), static_dir=STATIC_DIR, today=lambda: date(2026, 11, 22))
            with serving(server) as origin, isolated_browser() as browser:
                page, _ = local_page(browser, origin)

                def create(resource, **data):
                    response = page.request.post(f"{origin}/api/{resource}", data=data)
                    self.assertTrue(response.ok, response.text())
                    return response.json()["id"]

                dream = create("dreams", title="巡演")
                annual = create("annual-goals", title="练两首现场曲", year=2026, dreamId=dream)
                month = create("month-goals", title="准备", month="2026-11", annualGoalId=annual)
                action = create("actions", title="准备曲目", kind="plan", date="2026-11-22", monthGoalId=month)
                page.goto(f"{origin}/#/dreams/{dream}")
                dialog = page.get_by_role("alertdialog")
                page.get_by_role("button", name="更多操作").click()
                page.get_by_role("menuitem", name="删除理想").click()
                expect(dialog).to_contain_text("关联的年度目标会保留")
                dialog.get_by_role("button", name="取消", exact=True).click()
                expect(page.get_by_role("heading", name="巡演", level=1)).to_be_visible()
                rejected = page.request.delete(f"{origin}/api/dreams/{dream}", headers={"Origin": "http://example.invalid"})
                self.assertEqual(rejected.status, 403)
                page.get_by_role("button", name="更多操作").click()
                page.get_by_role("menuitem", name="删除理想").click()
                dialog.get_by_role("button", name="删除理想", exact=True).click()
                expect(page.get_by_text("还没有理想。")).to_be_visible()

                page.goto(f"{origin}/#/annual-plan/month-goals/{month}?year=2026")
                page.get_by_role("button", name="更多操作", exact=True).click()
                page.get_by_role("menuitem", name="删除月目标").click()
                expect(dialog).to_contain_text("每日事项和练习会保留")
                dialog.get_by_role("button", name="删除月目标", exact=True).click()
                expect(page).to_have_url(re.compile(r"/annual-plan\?year=2026$"))
                expect(page.get_by_text("还没有月目标。")).to_be_visible()
                remaining = page.request.get(f"{origin}/api/actions/{action}").json()
                self.assertEqual(remaining["title"], "准备曲目")
                self.assertNotIn("kind", remaining)
                goals = page.get_by_role("region", name="年度目标")
                expect(goals.get_by_role("link", name="巡演")).to_have_count(0)
                goals.get_by_role("button", name="「练两首现场曲」的更多操作").click()
                page.get_by_role("menuitem", name="删除年度目标").click()
                dialog.get_by_role("button", name="删除年度目标", exact=True).click()
                expect(page.get_by_text("本年还没有年度目标。")).to_be_visible()
                page.reload()
                expect(page.get_by_text("本年还没有年度目标。")).to_be_visible()
