from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.api_validation import ApiError
from backend.backup import export_backup, replace_records, verified_backup
from backend.database import connect, initialize_database
from backend.plan_api import read_resource, write_resource
from backend.wealth import delete_wealth_record


class WealthTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.database = initialize_database(self.root / "profile")
        self.today = date(2026, 11, 30)

    def read(self, resource, query=""):
        return read_resource(self.database, self.today, f"/api/{resource}", query)

    def write(self, resource, payload, method="PATCH"):
        return write_resource(self.database, self.today, f"/api/{resource}", method, payload)

    def cash_flow(self, month, **amounts):
        self.write("wealth-cash-flow", {"month": month, **amounts})

    def review(self, month, operation, balances=None):
        return self.write("wealth-review", {"month": month, "operation": operation, "balances": balances or {}})

    def add_items(self):
        asset = self.write("wealth-items", {"name": "储蓄", "kind": "asset"}, "POST")
        debt = self.write("wealth-items", {"name": "房贷", "kind": "liability"}, "POST")
        return str(asset["id"]), str(debt["id"])

    def test_a07_a09_zero_missing_partial_and_historical_cash_flow(self):
        self.cash_flow("2026-01", income=1_000_000, expenses=600_000)
        self.cash_flow("2026-02", income=800_000, expenses=500_000)
        annual = self.read("wealth")
        self.assertEqual(annual["months"][0]["surplus"], 400_000)
        self.assertEqual(annual["cashFlow"], {
            "income": 1_800_000, "expenses": 1_100_000, "surplus": 700_000,
            "recorded": 2, "missing": list(range(3, 13)),
        })
        self.cash_flow("2026-03", income=0)
        annual = self.read("wealth")
        self.assertEqual(annual["months"][2]["income"], 0)
        self.assertIsNone(annual["months"][2]["surplus"])
        self.assertEqual(annual["cashFlow"]["recorded"], 2)
        self.cash_flow("2026-03", expenses=0)
        self.cash_flow("2026-02", expenses=450_000)
        annual = self.read("wealth")
        self.assertEqual(annual["months"][1]["surplus"], 350_000)
        self.assertEqual(annual["cashFlow"], {
            "income": 1_800_000, "expenses": 1_050_000, "surplus": 750_000,
            "recorded": 3, "missing": list(range(4, 13)),
        })
        self.cash_flow("2026-04", income=31, expenses=32)
        self.assertEqual(self.read("wealth")["months"][3]["surplus"], -1)

    def test_a13_complete_year_and_next_year_are_independent(self):
        for month in range(1, 13):
            self.cash_flow(f"2025-{month:02}", income=800_000, expenses=500_000)
        self.cash_flow("2026-01", income=900_000, expenses=600_000)
        self.assertEqual(self.read("wealth", "year=2025")["cashFlow"], {
            "income": 9_600_000, "expenses": 6_000_000, "surplus": 3_600_000,
            "recorded": 12, "missing": [],
        })
        self.assertEqual(self.read("wealth")["cashFlow"]["income"], 900_000)

    def test_a08_drafts_confirmations_and_year_end_use_independent_months(self):
        asset, debt = self.add_items()
        self.review("2025-12", "confirm", {asset: 8_000_000, debt: 2_000_000})
        self.review("2026-11", "confirm", {asset: 9_800_000, debt: 1_500_000})
        self.cash_flow("2026-12", income=0)
        self.review("2026-12", "carry")
        self.review("2026-12", "draft", {asset: 10_000_000})
        annual = self.read("wealth")
        self.assertEqual(annual["latestConfirmed"], {"month": "2026-11", "netWorth": 8_300_000})
        self.assertEqual(annual["months"][11]["draft"], {int(asset): 10_000_000, int(debt): 1_500_000})
        self.assertIsNone(annual["months"][11]["confirmed"])
        self.assertIsNone(annual["yearEnd"])

        self.review("2026-12", "confirm")
        annual = self.read("wealth")
        self.assertEqual(annual["yearEnd"], 8_500_000)
        self.assertEqual(annual["yearChange"], 2_500_000)
        self.assertEqual(annual["months"][10]["confirmed"]["netWorth"], 8_300_000)
        self.assertEqual(annual["months"][11]["income"], 0)
        self.assertIsNone(annual["months"][11]["expenses"])
        self.assertIsNone(self.read("wealth", "year=2025")["yearChange"])
        self.assertEqual(self.read("wealth-summary"), {"month": "2026-12", "netWorth": 8_500_000})

        self.review("2026-11", "draft", {asset: 0, debt: None})
        self.assertEqual(self.read("wealth")["months"][10]["confirmed"]["netWorth"], 8_300_000)
        self.review("2026-11", "confirm")
        self.assertEqual(self.read("wealth")["months"][10]["confirmed"]["netWorth"], 0)
        self.assertEqual(self.read("wealth")["yearEnd"], 8_500_000)

    def test_a09_reminder_uses_calendar_and_reading_does_not_create_a_review(self):
        for current, expected in (
            (date(2025, 2, 27), None),
            (date(2025, 2, 28), "2025-02"),
            (date(2024, 2, 28), None),
            (date(2024, 2, 29), "2024-02"),
            (date(2025, 12, 31), "2025-12"),
            (date(2026, 1, 1), None),
        ):
            self.today = current
            with self.subTest(current=current):
                expected_reminder = {"month": expected, "completed": False} if expected else None
                self.assertEqual(self.read("actions").get("wealthReview"), expected_reminder)
                self.assertEqual(self.read("actions").get("wealthReview"), expected_reminder)
                self.assertEqual(self.read("actions", "date=2026-01-02").get("wealthReview"), None)
        with closing(connect(self.database)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM wealth_reviews").fetchone()[0], 0)
        asset, _ = self.add_items()
        self.review("2025-12", "confirm", {asset: 100})
        self.review("2026-01", "carry")
        self.assertEqual(self.read("wealth")["months"][0]["draft"], {int(asset): 100})
        self.today = date(2025, 12, 31)
        self.assertEqual(self.read("actions")["wealthReview"], {"month": "2025-12", "completed": True})

    def test_invalid_writes_leave_previous_data_intact(self):
        asset, _ = self.add_items()
        self.review("2026-11", "confirm", {asset: 100})
        self.cash_flow("2026-11", income=10, expenses=5)
        expected = self.read("wealth")
        for invalid_fields in ({"income": -1}, {"income": True}, {"expenses": 3.25}, {"expenses": 10**16}):
            with self.assertRaises(ApiError):
                self.cash_flow("2026-11", **invalid_fields)
        with self.assertRaises(ApiError):
            self.cash_flow("2026-13", income=100)
        with self.assertRaises(ApiError):
            self.review("2026-11", "confirm", {asset: 0, "200": 100})
        with self.assertRaises(ApiError):
            self.review("2026-11", "carry")
        with self.assertRaises(ApiError):
            self.review("2026-09", "confirm")
        self.assertEqual(self.read("wealth"), expected)

    def test_backup_keeps_project_identity_balances_draft_and_zero_cash_flow(self):
        asset, debt = self.add_items()
        self.review("2026-11", "confirm", {asset: 17243, debt: 50001})
        self.review("2026-12", "carry")
        self.review("2026-12", "draft", {asset: 0})
        self.cash_flow("2026-12", income=0, expenses=0)
        expected = self.read("wealth")
        backup = self.root / "backup.lifeos"
        export_backup(self.database, backup)
        self.database = initialize_database(self.root / "restored")
        with verified_backup(backup) as (source, _):
            replace_records(self.database, source)
        self.assertEqual(self.read("wealth"), expected)
        self.review("2026-12", "confirm")
        self.assertEqual(self.read("wealth")["yearEnd"], -50001)

    def test_deleting_reviews_cash_flow_and_items_keeps_independent_balances(self):
        asset, debt = self.add_items()
        self.cash_flow("2026-11", income=100, expenses=50)
        self.cash_flow("2026-12", income=90, expenses=10)
        self.review("2026-11", "confirm", {asset: 500, debt: 100})
        self.review("2026-12", "confirm", {debt: 0})
        self.review("2026-11", "draft", {asset: 400})

        self.review("2026-11", "delete-draft")
        november = self.read("wealth")["months"][10]
        self.assertIsNone(november["draft"])
        self.assertEqual(november["confirmed"]["netWorth"], 400)

        self.assertTrue(delete_wealth_record(self.database, "wealth-items", int(debt)))
        self.assertFalse(delete_wealth_record(self.database, "wealth-items", int(debt)))
        self.assertEqual(self.read("wealth-summary"), {"month": "2026-11", "netWorth": 500})
        self.assertIsNone(self.read("wealth")["months"][11]["confirmed"])
        self.review("2026-11", "draft", {asset: 300})
        self.review("2026-11", "delete-confirmed")
        self.cash_flow("2026-11", income=None, expenses=None)
        annual = self.read("wealth")
        november, december = annual["months"][10:]
        self.assertEqual(november["draft"], {int(asset): 300})
        self.assertIsNone(november["confirmed"])
        self.assertIsNone(november["income"])
        self.assertIsNone(november["expenses"])
        self.assertEqual(december["surplus"], 80)
        self.assertEqual(self.read("actions")["wealthReview"], {"month": "2026-11", "completed": False})

    def test_new_wealth_item_reuses_vacancy_at_id_limit(self):
        with closing(connect(self.database)) as connection, connection:
            connection.execute("INSERT INTO wealth_items (id, name, kind) VALUES (1000, '旧项目', 'asset')")
        inserted = self.write("wealth-items", {"name": "新项目", "kind": "asset"}, "POST")
        self.assertEqual(inserted["id"], 1)
