from calendar import monthrange
from contextlib import closing
from datetime import date
from pathlib import Path
import re
import sqlite3

from .api_validation import calendar_month, invalid, read_fields, title
from .database import WEALTH_AMOUNT_LIMIT, connect


def previous_month(month: str) -> str | None:
    year, number = map(int, month.split("-"))
    if number > 1:
        return f"{year:04d}-{number - 1:02d}"
    return f"{year - 1:04d}-12" if year > 1 else None


def review_values(connection: sqlite3.Connection, month: str | None, stage: str) -> dict | None:
    if not connection.execute(
        "SELECT 1 FROM wealth_reviews WHERE month = ? AND stage = ?", (month, stage),
    ).fetchone():
        return None
    return dict(connection.execute(
        "SELECT item_id, amount FROM wealth_balances WHERE month = ? AND stage = ?", (month, stage),
    ).fetchall())


def confirmed_totals(balances: dict, assets: set) -> dict:
    asset_total = sum(value for item, value in balances.items() if item in assets)
    liability_total = sum(value for item, value in balances.items() if item not in assets)
    return {
        "balances": balances, "assets": asset_total, "liabilities": liability_total,
        "netWorth": asset_total - liability_total,
    }


def wealth_snapshot(path: Path, today: date, year: int) -> dict:
    start = f"{year:04d}-01"
    end = f"{year:04d}-12"
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN")
        items = [dict(row) for row in connection.execute("SELECT id, name, kind FROM wealth_items ORDER BY id")]
        assets = {item["id"] for item in items if item["kind"] == "asset"}
        cash_flow = {row["month"]: row for row in connection.execute(
            "SELECT * FROM wealth_cash_flow WHERE month BETWEEN ? AND ?", (start, end),
        )}
        reviews = {(row["month"], row["stage"]): {} for row in connection.execute(
            "SELECT month, stage FROM wealth_reviews WHERE month BETWEEN ? AND ?",
            (previous_month(start) or start, end),
        )}
        for month, stage, item_id, amount in connection.execute(
            "SELECT month, stage, item_id, amount FROM wealth_balances WHERE month BETWEEN ? AND ?",
            (previous_month(start) or start, end),
        ):
            reviews[month, stage][item_id] = amount

    months = []
    latest = None
    missing = []
    for number in range(1, 13):
        month = f"{year:04d}-{number:02d}"
        flow = cash_flow.get(month)
        income, expenses = (flow["income"], flow["expenses"]) if flow is not None else (None, None)
        surplus = None
        if income is None or expenses is None:
            missing.append(number)
        else:
            surplus = income - expenses
        confirmed_balances = reviews.get((month, "confirmed"))
        confirmed = None
        if confirmed_balances is not None:
            confirmed = confirmed_totals(confirmed_balances, assets)
            latest = {"month": month, "netWorth": confirmed["netWorth"]}
        draft = reviews.get((month, "draft"))
        months.append({
            "month": month, "income": income, "expenses": expenses, "surplus": surplus,
            "confirmed": confirmed, "draft": draft,
            "canCarry": draft is None and confirmed is None and (previous_month(month), "confirmed") in reviews,
        })

    income = sum(month["income"] or 0 for month in months)
    expenses = sum(month["expenses"] or 0 for month in months)
    december = months[-1]["confirmed"]
    year_end = december["netWorth"] if december is not None else None
    previous_december = reviews.get((previous_month(start), "confirmed"))
    year_change = None
    if year_end is not None and previous_december is not None:
        year_change = year_end - confirmed_totals(previous_december, assets)["netWorth"]
    return {
        "year": year, "today": today.isoformat(), "items": items, "months": months,
        "cashFlow": {
            "income": income, "expenses": expenses, "surplus": income - expenses,
            "recorded": 12 - len(missing), "missing": missing,
        },
        "latestConfirmed": latest, "yearEnd": year_end, "yearChange": year_change,
    }


def wealth_summary(path: Path) -> dict:
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN")
        row = connection.execute(
            "SELECT max(month) FROM wealth_reviews WHERE stage = 'confirmed'",
        ).fetchone()
        month = row[0]
        if month is None:
            return {"month": None, "netWorth": None}
        net_worth = connection.execute("""
            SELECT coalesce(sum(CASE i.kind WHEN 'asset' THEN b.amount ELSE -b.amount END), 0)
            FROM wealth_balances AS b JOIN wealth_items AS i ON b.item_id = i.id
            WHERE b.month = ? AND b.stage = 'confirmed'
        """, (month,)).fetchone()[0]
        return {"month": month, "netWorth": net_worth}


def month_end_review(path: Path, day: date) -> dict | None:
    if day.day != monthrange(day.year, day.month)[1]:
        return None
    month = day.isoformat()[:7]
    with closing(connect(path)) as connection:
        confirmed = connection.execute(
            "SELECT 1 FROM wealth_reviews WHERE month = ? AND stage = 'confirmed'", (month,),
        ).fetchone() is not None
    return {"month": month, "completed": confirmed}


def amount(value: object) -> int | None:
    if value is None or (type(value) is int and 0 <= value <= WEALTH_AMOUNT_LIMIT):
        return value
    raise invalid("请输入 0 至 9,999,999,999.99 元，最多两位小数。")


def save_cash_flow(path: Path, payload: dict) -> dict:
    fields = read_fields(
        payload, {"month": calendar_month, "income": amount, "expenses": amount}, required=("month",),
    )
    month = fields.pop("month")
    if not fields:
        raise invalid("请填写收入或支出。")
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT income, expenses FROM wealth_cash_flow WHERE month = ?", (month,)).fetchone()
        values = {"income": None, "expenses": None} if row is None else dict(row)
        values.update(fields)
        if values["income"] is None and values["expenses"] is None:
            connection.execute("DELETE FROM wealth_cash_flow WHERE month = ?", (month,))
        else:
            connection.execute("""
                INSERT INTO wealth_cash_flow (month, income, expenses) VALUES (?, ?, ?)
                ON CONFLICT (month) DO UPDATE SET income = excluded.income, expenses = excluded.expenses
            """, (month, values["income"], values["expenses"]))
        return {"month": month, **values}


def review_operation(value: object) -> str:
    if value in ("carry", "draft", "confirm", "delete-draft", "delete-confirmed"):
        return value
    raise invalid("盘点操作无效。")


def balance_changes(value: object) -> dict:
    if not isinstance(value, dict) or len(value) > 1000:
        raise invalid("盘点项目无效。")
    changes = {}
    for key, balance in value.items():
        if not isinstance(key, str) or not re.fullmatch(r"[1-9][0-9]{0,3}", key):
            raise invalid("盘点项目无效。")
        changes[int(key)] = amount(balance)
    return changes


def save_review(path: Path, payload: dict) -> dict:
    fields = read_fields(payload, {
        "month": calendar_month, "operation": review_operation, "balances": balance_changes,
    }, required=("month", "operation"))
    month, operation, changes = fields["month"], fields["operation"], fields.get("balances", {})
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if operation in ("delete-draft", "delete-confirmed"):
            if changes:
                raise invalid("请单独提交删除操作。")
            stage = operation.removeprefix("delete-")
            connection.execute("DELETE FROM wealth_reviews WHERE month = ? AND stage = ?", (month, stage))
            return {"month": month, "stage": stage, "balances": None}
        known = {row[0] for row in connection.execute("SELECT id FROM wealth_items")}
        if changes.keys() - known:
            raise invalid("找不到盘点项目。")
        draft = review_values(connection, month, "draft")
        confirmed = review_values(connection, month, "confirmed")
        if operation == "carry":
            if draft is not None or confirmed is not None or changes:
                raise invalid("本月已有盘点，请打开原记录。")
            values = review_values(connection, previous_month(month), "confirmed")
            if values is None:
                raise invalid("上月还没有已确认的盘点。")
        else:
            values = draft if draft is not None else (confirmed or {})
            for item, balance in changes.items():
                if balance is None:
                    values.pop(item, None)
                else:
                    values[item] = balance

        stage = "confirmed" if operation == "confirm" else "draft"
        if stage == "confirmed" and not values:
            raise invalid("请至少填写一项资产余额或剩余欠款，零值也可以确认。")
        connection.execute(
            "INSERT OR IGNORE INTO wealth_reviews (month, stage) VALUES (?, ?)", (month, stage),
        )
        connection.execute("DELETE FROM wealth_balances WHERE month = ? AND stage = ?", (month, stage))
        connection.executemany(
            "INSERT INTO wealth_balances (month, stage, item_id, amount) VALUES (?, ?, ?, ?)",
            [(month, stage, item, balance) for item, balance in values.items()],
        )
        if stage == "confirmed":
            connection.execute("DELETE FROM wealth_reviews WHERE month = ? AND stage = 'draft'", (month,))
        return {"month": month, "stage": stage, "balances": values}


def item_kind(value: object) -> str:
    if value not in ("asset", "liability"):
        raise invalid("请选择资产或负债。")
    return value


def save_item(path: Path, payload: dict, item_id: int | None) -> dict | None:
    def item_name(value):
        return title(value, "项目名称")

    validators = {"name": item_name, "kind": item_kind} if item_id is None else {"name": item_name}
    fields = read_fields(payload, validators, required=validators)
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            if item_id is None:
                occupied = {row[0] for row in connection.execute("SELECT id FROM wealth_items")}
                if len(occupied) >= 1000:
                    raise invalid("已达到 1,000 个资产负债项目的上限。")
                item_id = max(occupied, default=0) + 1
                if item_id > 1000:
                    item_id = next(candidate for candidate in range(1, 1001) if candidate not in occupied)
                connection.execute(
                    "INSERT INTO wealth_items (id, name, kind) VALUES (?, ?, ?)", (item_id, fields["name"], fields["kind"]),
                )
            else:
                connection.execute("UPDATE wealth_items SET name = ? WHERE id = ?", (fields["name"], item_id))
        except sqlite3.IntegrityError as error:
            if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                raise invalid("同类别下已存在此项目。") from None
            raise
        row = connection.execute("SELECT id, name, kind FROM wealth_items WHERE id = ?", (item_id,)).fetchone()
        return dict(row) if row else None


def delete_wealth_record(path: Path, resource: str, record_id: int) -> bool:
    if resource != "wealth-items":
        return False
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        affected = connection.execute("""
            SELECT month FROM wealth_balances WHERE item_id = ? AND stage = 'confirmed'
        """, (record_id,)).fetchall()
        connection.execute("DELETE FROM wealth_balances WHERE item_id = ?", (record_id,))
        connection.executemany("""
            DELETE FROM wealth_reviews
            WHERE month = ? AND stage = 'confirmed'
                AND NOT EXISTS (
                    SELECT 1 FROM wealth_balances
                    WHERE wealth_balances.month = wealth_reviews.month AND wealth_balances.stage = 'confirmed'
                )
        """, affected)
        return connection.execute("DELETE FROM wealth_items WHERE id = ?", (record_id,)).rowcount != 0
