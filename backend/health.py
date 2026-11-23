from contextlib import closing
from datetime import date
from pathlib import Path

from .api_validation import calendar_date, identifier, invalid, nullable, read_fields, title
from .database import connect


SCHEDULE_SELECT = """
    SELECT id, name, starts_on AS startsOn, interval_days AS intervalDays, ends_on AS endsOn
    FROM health_schedules
"""
RECORD_SELECT = """
    SELECT id, recorded_on AS date, kind, name, value FROM health_records
"""


def occurrence_matches(schedule: dict, day: date) -> bool:
    start = date.fromisoformat(schedule["startsOn"])
    interval = schedule["intervalDays"]
    return (
        day >= start and (schedule["endsOn"] is None or day.isoformat() <= schedule["endsOn"])
        and ((day - start).days % interval == 0 if interval else day == start)
    )


def activity(schedule: dict, original: str, saved=None) -> dict:
    return {
        "scheduleId": schedule["id"], "name": schedule["name"], "originalDate": original,
        "date": saved["scheduled_date"] if saved else original,
        "performedOn": saved["performed_on"] if saved else None, "minutes": saved["minutes"] if saved else None,
    }


def read_day_activities(connection, day: date) -> list[dict]:
    current = day.isoformat()
    saved = connection.execute("""
        SELECT * FROM health_occurrences WHERE original_date = ? OR scheduled_date = ?
    """, (current, current)).fetchall()
    schedules = {row["id"]: dict(row) for row in connection.execute(SCHEDULE_SELECT)}
    explicit = {(row["schedule_id"], row["original_date"]) for row in saved}
    activities = [
        activity(schedules[row["schedule_id"]], row["original_date"], row)
        for row in saved if row["scheduled_date"] == current and not row["cancelled"]
    ]
    activities.extend(
        activity(schedule, current) for key, schedule in schedules.items()
        if (key, current) not in explicit and occurrence_matches(schedule, day)
    )
    return sorted(activities, key=lambda entry: (entry["scheduleId"], entry["originalDate"]))


def day_activities(path: Path, day: date) -> list[dict]:
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN")
        return read_day_activities(connection, day)


def health_snapshot(path: Path, today: date, day: date) -> dict:
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN")
        records = [dict(row) for row in connection.execute(f"{RECORD_SELECT} ORDER BY recorded_on DESC, id DESC")]
        records.extend(dict(row) for row in connection.execute("""
            SELECT NULL AS id, occurrence.performed_on AS date, 'exercise' AS kind, schedule.name,
                occurrence.minutes AS value, occurrence.schedule_id AS scheduleId,
                occurrence.original_date AS originalDate, occurrence.scheduled_date AS scheduledDate
            FROM health_occurrences AS occurrence JOIN health_schedules AS schedule ON schedule.id = occurrence.schedule_id
            WHERE occurrence.minutes IS NOT NULL
            ORDER BY occurrence.performed_on DESC, occurrence.schedule_id, occurrence.original_date
        """))
        records.sort(key=lambda row: row["date"], reverse=True)
        return {
            "today": today.isoformat(), "date": day.isoformat(), "records": records,
            "schedules": [dict(row) for row in connection.execute(f"{SCHEDULE_SELECT} ORDER BY id")],
            "activities": read_day_activities(connection, day),
        }


def health_kind(value: object) -> str:
    if value not in ("weight", "sleep", "exercise"):
        raise invalid("请选择体重、睡眠或运动。")
    return value


def health_value(value: object, *, maximum: int = 100_000) -> int:
    if type(value) is not int or not 1 <= value <= maximum:
        raise invalid("请填写有效的记录数值。")
    return value


def exercise_name(value: object) -> str:
    return title(value, "运动项目")


def save_health_record(path: Path, payload: dict, record_id: int | None) -> dict | None:
    validators = {"date": calendar_date, "value": health_value, "name": exercise_name}
    if record_id is None:
        validators["kind"] = health_kind
    fields = read_fields(payload, validators, required=("date", "kind", "value") if record_id is None else ())
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if record_id is None:
            values = {"name": "", **fields}
        else:
            record = connection.execute(f"{RECORD_SELECT} WHERE id = ?", (record_id,)).fetchone()
            if record is None:
                return None
            values = {**dict(record), **fields}
        kind = values["kind"]
        if kind == "exercise":
            exercise_name(values["name"])
        elif values["name"]:
            raise invalid("运动项目只用于运动记录。")
        health_value(values["value"], maximum=100_000 if kind == "weight" else 1440)
        parameters = (values["date"], kind, values["name"], values["value"])
        if record_id is None:
            record_id = connection.execute(
                "INSERT INTO health_records (recorded_on, kind, name, value) VALUES (?, ?, ?, ?)", parameters,
            ).lastrowid
        else:
            connection.execute(
                "UPDATE health_records SET recorded_on = ?, kind = ?, name = ?, value = ? WHERE id = ?",
                (*parameters, record_id),
            )
        return dict(connection.execute(f"{RECORD_SELECT} WHERE id = ?", (record_id,)).fetchone())


def interval_days(value: object) -> int:
    if type(value) is not int or value not in (0, 1, 7):
        raise invalid("请选择单次、每天或每周。")
    return value


def save_schedule(path: Path, payload: dict, record_id: int | None) -> dict | None:
    if record_id is None:
        fields = read_fields(payload, {
            "name": exercise_name, "startsOn": calendar_date, "intervalDays": interval_days,
            "endsOn": nullable(calendar_date),
        }, required=("name", "startsOn", "intervalDays"))
    else:
        fields = read_fields(payload, {"endsOn": nullable(calendar_date)})
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if record_id is None:
            values = {"endsOn": None, **fields}
        else:
            current = connection.execute(f"{SCHEDULE_SELECT} WHERE id = ?", (record_id,)).fetchone()
            if current is None:
                return None
            values = {**dict(current), **fields}
        if values["endsOn"] is not None and values["endsOn"] < values["startsOn"]:
            raise invalid("结束日期须在开始日期当天或之后。")
        if record_id is None:
            record_id = connection.execute(
                "INSERT INTO health_schedules (name, starts_on, interval_days, ends_on) VALUES (?, ?, ?, ?)",
                (values["name"], values["startsOn"], values["intervalDays"], values["endsOn"]),
            ).lastrowid
        else:
            connection.execute("UPDATE health_schedules SET ends_on = ? WHERE id = ?", (values["endsOn"], record_id))
        return dict(connection.execute(f"{SCHEDULE_SELECT} WHERE id = ?", (record_id,)).fetchone())


def save_occurrence(path: Path, payload: dict) -> dict:
    def validate_operation(value):
        if value not in ("delete-result", "delete-occurrence"):
            raise invalid("运动操作无效。")
        return value

    fields = read_fields(payload, {
        "scheduleId": identifier, "originalDate": calendar_date, "date": calendar_date,
        "performedOn": calendar_date, "minutes": lambda value: health_value(value, maximum=1440),
        "operation": validate_operation,
    }, required=("scheduleId", "originalDate"))
    schedule_id = fields.pop("scheduleId")
    original = fields.pop("originalDate")
    operation = fields.pop("operation", None)
    if operation is not None and fields:
        raise invalid("请单独提交删除操作。")
    if operation is None and (not fields or ("performedOn" in fields) != ("minutes" in fields)):
        raise invalid("请同时填写运动日期和实际分钟数。")
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        schedule = connection.execute(f"{SCHEDULE_SELECT} WHERE id = ?", (schedule_id,)).fetchone()
        if schedule is None:
            raise invalid("找不到运动安排。")
        saved = connection.execute(
            "SELECT * FROM health_occurrences WHERE schedule_id = ? AND original_date = ?", (schedule_id, original),
        ).fetchone()
        if saved is None and not occurrence_matches(dict(schedule), date.fromisoformat(original)):
            raise invalid("这一天没有该运动安排。")
        if saved and saved["cancelled"] and operation != "delete-occurrence":
            raise invalid("这一次运动已移除。")
        values = {**activity(dict(schedule), original, saved), **fields}
        cancelled = operation == "delete-occurrence"
        if cancelled and values["performedOn"] is not None:
            raise invalid("请先删除该运动结果。")
        if operation == "delete-result":
            if values["performedOn"] is None:
                return values
            values.update(performedOn=None, minutes=None)
        connection.execute("""
            INSERT INTO health_occurrences (schedule_id, original_date, scheduled_date, performed_on, minutes, cancelled)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (schedule_id, original_date) DO UPDATE SET scheduled_date = excluded.scheduled_date,
                performed_on = excluded.performed_on, minutes = excluded.minutes, cancelled = excluded.cancelled
        """, (schedule_id, original, values["date"], values["performedOn"], values["minutes"], int(cancelled)))
        if cancelled:
            values["cancelled"] = True
        return values


def delete_health_record(path: Path, resource: str, record_id: int) -> bool:
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if resource == "health-records":
            return connection.execute("DELETE FROM health_records WHERE id = ?", (record_id,)).rowcount != 0
        if resource != "health-schedules":
            return False
        connection.execute("""
            INSERT INTO health_records (recorded_on, kind, name, value)
            SELECT occurrence.performed_on, 'exercise', schedule.name, occurrence.minutes
            FROM health_occurrences AS occurrence JOIN health_schedules AS schedule ON schedule.id = occurrence.schedule_id
            WHERE schedule.id = ? AND occurrence.performed_on IS NOT NULL
        """, (record_id,))
        connection.execute("DELETE FROM health_occurrences WHERE schedule_id = ?", (record_id,))
        return connection.execute("DELETE FROM health_schedules WHERE id = ?", (record_id,)).rowcount != 0
