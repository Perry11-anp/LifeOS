from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3

from .database import RecordValidationError, connect, read_actions, require_reference


RECORD_COLUMNS = {
    "dreams": {"title": "title", "reason": "reason", "criteria": "criteria", "targetDate": "target_date"},
    "annual_goals": {
        "year": "year", "dreamId": "dream_id", "title": "title", "criteria": "criteria", "priority": "priority",
        "unit": "unit", "target": "target", "achieved": "achieved", "progress": "progress", "completed": "completed",
    },
    "month_goals": {
        "annualGoalId": "annual_goal_id", "month": "month", "title": "title", "expected": "expected", "review": "review",
    },
    "skills": {"name": "name"},
}

RECORD_DEFAULTS = {
    "dreams": {"reason": "", "criteria": "", "targetDate": None},
    "annual_goals": {
        "dreamId": None, "criteria": "", "priority": "", "unit": None, "target": None,
        "achieved": None, "progress": "", "completed": False,
    },
    "month_goals": {"expected": "", "review": ""},
    "skills": {},
}


def annual_goal_completed(row: sqlite3.Row) -> bool:
    return bool(row["completed"]) if row["target"] is None else row["achieved"] >= row["target"]


def serialize_record(table: str, row: sqlite3.Row) -> dict:
    result = {"id": row["id"]}
    result.update({field: row[column] for field, column in RECORD_COLUMNS[table].items()})
    if table == "annual_goals":
        result["completed"] = annual_goal_completed(row)
    return result


def save_record(database_path: Path, table: str, changes: dict, record_id=None):
    columns = RECORD_COLUMNS[table]
    with closing(connect(database_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        old = None
        if record_id is not None:
            old = connection.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone()
            if old is None:
                return None

        values = RECORD_DEFAULTS[table].copy() if old is None else {field: old[column] for field, column in columns.items()}
        values.update(changes)
        if table == "annual_goals":
            validate_annual_goal(connection, values, changes, old)
        if table == "month_goals":
            annual = require_reference(connection, "annual_goals", values["annualGoalId"], "找不到所属年度目标。")
            if int(values["month"][:4]) != annual["year"]:
                raise RecordValidationError("月目标须属于该年度目标的年份。")

        parameters = tuple(values[field] for field in columns)
        if old is None:
            names = ", ".join(columns.values())
            placeholders = ", ".join("?" for _ in columns)
            cursor = connection.execute(f"INSERT INTO {table} ({names}) VALUES ({placeholders})", parameters)
            record_id = cursor.lastrowid
        else:
            assignments = ", ".join(f"{column} = ?" for column in columns.values())
            connection.execute(f"UPDATE {table} SET {assignments} WHERE id = ?", (*parameters, record_id))
        return serialize_record(table, connection.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone())


def delete_planning_record(database_path: Path, resource: str, record_id: int) -> bool:
    statements = {
        "dreams": ("UPDATE annual_goals SET dream_id = NULL WHERE dream_id = ?",),
        "annual-goals": (
            "UPDATE moments SET annual_goal_id = NULL WHERE annual_goal_id = ?",
            """UPDATE actions SET month_goal_id = NULL, kind = CASE WHEN kind = 'plan' THEN 'temporary' ELSE kind END
               WHERE month_goal_id IN (SELECT id FROM month_goals WHERE annual_goal_id = ?)""",
            "DELETE FROM month_goals WHERE annual_goal_id = ?",
        ),
        "month-goals": (
            """UPDATE actions SET month_goal_id = NULL, kind = CASE WHEN kind = 'plan' THEN 'temporary' ELSE kind END
               WHERE month_goal_id = ?""",
        ),
        "skills": ("DELETE FROM actions WHERE skill_id = ?",),
        "actions": (
            """UPDATE career_projects SET next_step = (SELECT title FROM actions WHERE id = next_action_id),
               next_action_id = NULL WHERE next_action_id = ?""",
            "UPDATE career_communications SET action_id = NULL WHERE action_id = ?",
        ),
    }
    table = resource.replace("-", "_")
    with closing(connect(database_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        for statement in statements[resource]:
            connection.execute(statement, (record_id,))
        return connection.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,)).rowcount == 1


def validate_annual_goal(connection: sqlite3.Connection, values: dict, changes: dict, old):
    require_reference(connection, "dreams", values["dreamId"], "找不到关联的人生理想。")
    if old is not None and values["year"] != old["year"]:
        linked = connection.execute("SELECT 1 FROM month_goals WHERE annual_goal_id = ? LIMIT 1", (old["id"],)).fetchone()
        if linked:
            raise RecordValidationError("该年度目标已有月目标，无法更改年份。")

    if values["target"] is None and values["unit"] is None:
        if changes.get("achieved") is not None:
            raise RecordValidationError("请先填写目标数量和单位。")
        values["achieved"] = None
    elif values["target"] is None or values["unit"] is None:
        raise RecordValidationError("请一并填写目标数量和单位。")
    else:
        if values["achieved"] is None:
            values["achieved"] = 0
        values["completed"] = False


def planning_snapshot(database_path: Path, today: date, year: int) -> dict:
    with closing(connect(database_path)) as connection, connection:
        connection.execute("BEGIN")
        years = {row[0] for row in connection.execute("SELECT DISTINCT year FROM annual_goals")}
        dreams = connection.execute("SELECT * FROM dreams ORDER BY id").fetchall()
        annual_choice_rows = connection.execute("""
            SELECT id, dream_id AS dreamId, year, title, completed, target, achieved
            FROM annual_goals ORDER BY year DESC, id
        """).fetchall()
        annual_choices = [
            {**{key: row[key] for key in ("id", "dreamId", "year", "title")}, "completed": annual_goal_completed(row)}
            for row in annual_choice_rows
        ]
        annual_goals = connection.execute("SELECT * FROM annual_goals WHERE year = ? ORDER BY id", (year,)).fetchall()
        month_goals = connection.execute("""
            SELECT month.* FROM month_goals AS month
            JOIN annual_goals AS annual ON annual.id = month.annual_goal_id
            WHERE annual.year = ? ORDER BY month.month, month.id
        """, (year,)).fetchall()
        return {
            "today": today.isoformat(),
            "year": year,
            "years": sorted(years | {today.year, year}, reverse=True),
            "dreams": [serialize_record("dreams", row) for row in dreams],
            "dreamLinks": [
                {key: choice[key] for key in ("id", "dreamId", "year", "title")}
                for choice in annual_choices if choice["dreamId"] is not None
            ],
            "annualChoices": annual_choices,
            "annualGoals": [serialize_record("annual_goals", row) for row in annual_goals],
            "monthGoals": [serialize_record("month_goals", row) for row in month_goals],
            "actions": read_actions(connection, "annual.year = ? AND a.is_scheduled = 1", (year,)),
        }


def practice_snapshot(database_path: Path, today: date) -> dict:
    with closing(connect(database_path)) as connection, connection:
        connection.execute("BEGIN")
        skills = connection.execute("SELECT id, name FROM skills ORDER BY id").fetchall()
        return {
            "today": today.isoformat(),
            "skills": [dict(row) for row in skills],
            "actions": read_actions(connection, "a.kind = 'practice'"),
        }
