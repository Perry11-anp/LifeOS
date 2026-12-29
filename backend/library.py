import base64
from contextlib import closing
from datetime import date
from functools import partial
import hashlib
from pathlib import Path

from .api_validation import calendar_date, calendar_year, identifier, invalid, nullable, read_fields, text, title
from .database import connect, read_actions, require_reference


MAX_IMAGE_BYTES = 8 * 1024 * 1024
IMAGE_TYPES = ("image/png", "image/jpeg", "image/webp")


def choice(choices, message):
    def validate(value):
        if value not in choices:
            raise invalid(message)
        return value
    return validate


def rating(value):
    if type(value) is not int or not 1 <= value <= 10:
        raise invalid("请填写 1 至 10 的整数评分。")
    return value


def image_type(content):
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "image/webp"
    raise invalid("请选择 PNG、JPEG 或 WebP 图片。")


def decode_image(value):
    fields = read_fields(value, {
        "name": partial(title, name="文件名"), "data": lambda data: data,
    }, required=("name", "data"))
    encoded = fields["data"]
    if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_IMAGE_BYTES + 2) // 3):
        raise invalid("图片最大支持 8 MB。")
    try:
        content = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise invalid("无法读取图片，请重新选择。") from None
    if len(content) > MAX_IMAGE_BYTES:
        raise invalid("图片最大支持 8 MB。")
    return fields["name"], image_type(content), content, hashlib.sha256(content).hexdigest()


PARENT_FIELDS = {
    "name": partial(title, name="名称"), "description": partial(text, name="说明"),
}
LEARNING_FIELDS = {
    "directionId": identifier, "name": partial(title, name="资料名称"),
    "kind": choice(("book", "course", "other"), "请选择书籍、课程或其他资料。"),
    "status": choice(("planned", "active", "completed"), "请选择学习状态。"),
    "notes": partial(text, name="学习笔记", maximum=8000),
    "application": partial(text, name="应用与成果", maximum=8000),
}
HOBBY_FIELDS = {
    "hobbyId": identifier, "name": partial(title, name="活动或作品名称"),
    "kind": choice(("activity", "work"), "请选择活动或作品。"),
    "date": calendar_date,
    "notes": partial(text, name="记录与感受", maximum=8000),
    "location": partial(text, name="地点", maximum=200, single_line=True),
    "rating": nullable(rating), "image": nullable(decode_image),
}
MOMENT_FIELDS = {
    "title": partial(title, name="时刻名称"), "year": calendar_year, "date": nullable(calendar_date),
    "significance": partial(text, name="意义", maximum=8000), "goalId": nullable(identifier),
}
JOURNAL_FIELDS = {
    "date": calendar_date,
    "feeling": partial(text, name="今日核心感受", maximum=200, single_line=True),
    "wins": partial(text, name="今日的成功小事"), "event": partial(text, name="情绪觉察时刻"),
    "emotion": partial(text, name="当时的感受"), "need": partial(text, name="情绪提醒的需要"),
    "hope": partial(text, name="明日小期待"), "other": partial(text, name="其他", maximum=8000),
}

COLUMNS = {
    "learning_directions": {"name": "name", "description": "description"},
    "learning_resources": {
        "directionId": "direction_id", "name": "name", "kind": "kind", "status": "status",
        "notes": "notes", "application": "application",
    },
    "hobbies": {"name": "name", "description": "description"},
    "hobby_entries": {
        "hobbyId": "hobby_id", "name": "name", "kind": "kind", "date": "occurred_on",
        "notes": "notes", "location": "location", "rating": "rating", "attachmentId": "attachment_id",
    },
    "moments": {
        "title": "title", "year": "year", "date": "occurred_on",
        "significance": "significance", "goalId": "annual_goal_id",
    },
    "journal_entries": {"date": "occurred_on", **{field: field for field in JOURNAL_FIELDS if field != "date"}},
}
VALIDATORS = {
    "learning_directions": PARENT_FIELDS, "hobbies": PARENT_FIELDS,
    "learning_resources": LEARNING_FIELDS, "hobby_entries": HOBBY_FIELDS, "moments": MOMENT_FIELDS,
    "journal_entries": JOURNAL_FIELDS,
}
REQUIRED = {
    "learning_directions": ("name",), "hobbies": ("name",),
    "learning_resources": ("directionId", "name", "kind", "status"),
    "hobby_entries": ("hobbyId", "name", "kind", "date"),
    "moments": ("title", "year"),
    "journal_entries": ("date",),
}


def records(connection, table, tail="", parameters=()) -> list[dict]:
    fields = ", ".join(f"{column} AS {name}" for name, column in COLUMNS[table].items())
    return [dict(row) for row in connection.execute(f"SELECT id, {fields} FROM {table} {tail}", parameters)]


def library_snapshot(path: Path, today: date, module: str) -> dict:
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN")
        if module == "learning":
            return {
                "today": today.isoformat(), "directions": records(connection, "learning_directions", "ORDER BY id"),
                "resources": records(connection, "learning_resources", "ORDER BY id"),
                "actions": read_actions(connection, "a.kind = 'learning'"),
            }
        if module == "hobbies":
            return {
                "today": today.isoformat(), "hobbies": records(connection, "hobbies", "ORDER BY id"),
                "entries": records(connection, "hobby_entries", "ORDER BY occurred_on DESC, id DESC"),
                "actions": read_actions(connection, "a.kind = 'hobby'"),
            }
        if module == "journal":
            return {
                "today": today.isoformat(), "entries": records(connection, "journal_entries", "ORDER BY occurred_on DESC"),
            }
        goals = [dict(row) for row in connection.execute("""
            SELECT id, title, year, CASE WHEN target IS NULL THEN completed ELSE achieved >= target END AS completed
            FROM annual_goals ORDER BY year DESC, id
        """)]
        return {
            "today": today.isoformat(), "goals": [{**goal, "completed": bool(goal["completed"])} for goal in goals],
            "moments": records(connection, "moments", "ORDER BY year DESC, occurred_on DESC, id DESC"),
        }


def journal_summary(path: Path, today: date) -> dict:
    """What the home page shows of the journal: whether today is written, and nothing of what was written."""
    with closing(connect(path)) as connection:
        written, month_count = connection.execute(
            "SELECT count(*) FILTER (WHERE occurred_on = ?), count(*) FROM journal_entries WHERE substr(occurred_on, 1, 7) = ?",
            (today.isoformat(), today.isoformat()[:7]),
        ).fetchone()
    return {"today": today.isoformat(), "written": bool(written), "monthCount": month_count}


def validate_journal_entry(connection, fields, previous):
    values = {**(previous or {}), **fields}
    if not any(values.get(field) for field in JOURNAL_FIELDS if field != "date"):
        raise invalid("请至少写一项。")
    same_day = connection.execute("SELECT id FROM journal_entries WHERE occurred_on = ?", (values["date"],)).fetchone()
    if same_day and same_day["id"] != (previous or {}).get("id"):
        raise invalid("这一天已经写过日记，请打开那一篇补写。")


def validate_moment(connection, fields, previous):
    values = {**(previous or {}), **fields}
    if values.get("date") and int(values["date"][:4]) != values["year"]:
        raise invalid("日期须属于填写的年份。")
    if fields.get("goalId") is not None and fields["goalId"] != (previous or {}).get("goalId"):
        goal = require_reference(connection, "annual_goals", fields["goalId"], "找不到关联的年度目标。")
        completed = goal["completed"] if goal["target"] is None else goal["achieved"] >= goal["target"]
        if not completed:
            raise invalid("请从已完成的年度目标记录成就。")


def save_library_record(path: Path, resource: str, payload: dict, record_id: int | None) -> dict | None:
    table = resource.replace("-", "_")
    fields = read_fields(payload, VALIDATORS[table], required=REQUIRED[table] if record_id is None else ())
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        previous = None
        if record_id is not None:
            matches = records(connection, table, "WHERE id = ?", (record_id,))
            if not matches:
                return None
            previous = matches[0]

        if "directionId" in fields:
            require_reference(connection, "learning_directions", fields["directionId"], "找不到学习方向。")
        if "hobbyId" in fields:
            require_reference(connection, "hobbies", fields["hobbyId"], "找不到关联的爱好。")
        if table == "moments":
            validate_moment(connection, fields, previous)
        if table == "journal_entries":
            validate_journal_entry(connection, fields, previous)
        obsolete = None
        if "image" in fields:
            image = fields.pop("image")
            obsolete = previous["attachmentId"] if previous else None
            fields["attachmentId"] = None if image is None else connection.execute(
                "INSERT INTO attachments (name, media_type, content, sha256) VALUES (?, ?, ?, ?)", image,
            ).lastrowid

        columns = [COLUMNS[table][field] for field in fields]
        if record_id is None:
            parameters = ", ".join("?" for _ in columns)
            record_id = connection.execute(
                f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({parameters})", tuple(fields.values()),
            ).lastrowid
        else:
            assignments = ", ".join(f"{column} = ?" for column in columns)
            connection.execute(f"UPDATE {table} SET {assignments} WHERE id = ?", (*fields.values(), record_id))
        if obsolete is not None:
            connection.execute("DELETE FROM attachments WHERE id = ?", (obsolete,))
        return records(connection, table, "WHERE id = ?", (record_id,))[0]


def read_attachment(path: Path, attachment_id: int):
    """Serves the images that a hobby entry or a page shows."""
    with closing(connect(path)) as connection:
        return connection.execute("""
            SELECT media_type, content FROM attachments AS a WHERE a.id = ? AND (
                EXISTS (SELECT 1 FROM hobby_entries WHERE attachment_id = a.id)
                OR EXISTS (SELECT 1 FROM page_attachments WHERE attachment_id = a.id)
            )
        """, (attachment_id,)).fetchone()


def delete_library_record(path: Path, resource: str, record_id: int) -> bool:
    table = resource.replace("-", "_")
    if table not in (*COLUMNS, "attachments"):
        return False
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if table == "learning_directions":
            connection.execute("""
                UPDATE actions SET kind = 'temporary', learning_resource_id = NULL
                WHERE learning_resource_id IN (SELECT id FROM learning_resources WHERE direction_id = ?)
            """, (record_id,))
            connection.execute("DELETE FROM learning_resources WHERE direction_id = ?", (record_id,))
        elif table == "learning_resources":
            connection.execute("""
                UPDATE actions SET kind = 'temporary', learning_resource_id = NULL WHERE learning_resource_id = ?
            """, (record_id,))
        elif table == "hobbies":
            connection.execute("UPDATE actions SET kind = 'temporary', hobby_id = NULL WHERE hobby_id = ?", (record_id,))
            delete_hobby_entries(connection, "hobby_id", record_id)
        elif table == "hobby_entries":
            return delete_hobby_entries(connection, "id", record_id)
        elif table == "attachments":
            # Page images change only through their page, whose body may still show them.
            if connection.execute("SELECT 1 FROM page_attachments WHERE attachment_id = ?", (record_id,)).fetchone():
                return False
            connection.execute("UPDATE hobby_entries SET attachment_id = NULL WHERE attachment_id = ?", (record_id,))
        return connection.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,)).rowcount > 0


def delete_hobby_entries(connection, column: str, record_id: int) -> bool:
    entries = connection.execute(
        f"DELETE FROM hobby_entries WHERE {column} = ? RETURNING attachment_id", (record_id,),
    ).fetchall()
    connection.executemany("DELETE FROM attachments WHERE id = ?", (tuple(row) for row in entries if row[0] is not None))
    return bool(entries)
