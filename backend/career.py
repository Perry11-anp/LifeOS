from contextlib import closing
from datetime import date
from functools import partial
from pathlib import Path

from .api_validation import boolean, calendar_date, identifier, invalid, nullable, read_fields, text, title
from .database import connect, read_actions, require_reference


def project_status(value: object) -> str:
    if value not in ("planned", "active", "completed"):
        raise invalid("请选择项目阶段。")
    return value


def frequency(value: object) -> int:
    if type(value) is not int or not 1 <= value <= 3650:
        raise invalid("联系频率须为 1 至 3650 天。")
    return value


# The to-do for getting in touch is named in the language of the page that plans it.
FOLLOW_UP_TITLES = {"zh-CN": "联系{}", "en": "Contact {}"}


def language(value: object) -> str:
    if not isinstance(value, str) or value not in FOLLOW_UP_TITLES:
        raise invalid("请求内容无效。")
    return value


PROJECT_FIELDS = {
    "name": partial(title, name="项目名称"),
    "status": project_status,
    "delivery": partial(text, name="交付成果"),
    "deadline": nullable(calendar_date),
    "nextStep": partial(text, name="下一步", maximum=200, single_line=True),
    "actionDate": nullable(calendar_date),
}
CONTACT_FIELDS = {
    "name": partial(text, name="联系人姓名", maximum=190, required=True, single_line=True),
    "background": partial(text, name="认识背景"),
    "frequency": nullable(frequency),
    "nextDate": nullable(calendar_date),
    "language": language,
}
COMMUNICATION_FIELDS = {
    "contactId": identifier,
    "date": calendar_date,
    "notes": partial(text, name="沟通要点", required=True),
    "nextDate": nullable(calendar_date),
    "language": language,
    "actionId": identifier,
}
TODO_FIELDS = {"projectId": identifier, "title": title}
CAREER_TABLES = {
    "career-projects": "career_projects", "career-contacts": "career_contacts",
    "career-communications": "career_communications", "career-todos": "career_todos",
}
PROJECT_SELECT = """
    SELECT p.id, p.name, p.status, p.delivery, p.deadline, coalesce(a.title, p.next_step) AS nextStep,
        a.id AS actionId, a.scheduled_date AS actionDate, coalesce(a.completed, 0) AS actionCompleted
    FROM career_projects AS p LEFT JOIN actions AS a ON a.id = p.next_action_id
"""
CONTACT_SELECT = """
    SELECT c.id, c.name, c.background, c.frequency_days AS frequency,
        a.id AS actionId, a.scheduled_date AS nextDate
    FROM career_contacts AS c LEFT JOIN actions AS a ON a.contact_id = c.id AND a.completed = 0
"""
COMMUNICATION_SELECT = """
    SELECT id, contact_id AS contactId, occurred_on AS date, notes, action_id AS actionId
    FROM career_communications
"""


def career_snapshot(path: Path, today: date) -> dict:
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN")
        return {
            "today": today.isoformat(),
            "projects": [project_data(row) for row in connection.execute(f"{PROJECT_SELECT} ORDER BY p.id")],
            "todos": [todo_data(row) for row in connection.execute(
                "SELECT id, project_id AS projectId, title, completed FROM career_todos ORDER BY id",
            )],
            "actions": read_actions(
                connection, "a.is_scheduled = 1 AND (a.kind = 'project' OR a.kind = 'contact')",
            ),
            "contacts": [dict(row) for row in connection.execute(f"{CONTACT_SELECT} ORDER BY c.id")],
            "communications": [dict(row) for row in connection.execute(
                f"{COMMUNICATION_SELECT} ORDER BY occurred_on DESC, id DESC",
            )],
        }


def todo_data(row) -> dict:
    return {**dict(row), "completed": bool(row["completed"])}


def delete_career_record(path: Path, resource: str, record_id: int) -> bool:
    table = CAREER_TABLES[resource]
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if table == "career_projects":
            connection.execute("UPDATE actions SET kind = 'temporary', project_id = NULL WHERE project_id = ?", (record_id,))
            connection.execute("DELETE FROM career_todos WHERE project_id = ?", (record_id,))
        elif table == "career_contacts":
            connection.execute("DELETE FROM career_communications WHERE contact_id = ?", (record_id,))
            connection.execute("UPDATE actions SET kind = 'temporary', contact_id = NULL WHERE contact_id = ?", (record_id,))
        return connection.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,)).rowcount > 0


def save_project_todo(path: Path, payload: dict, record_id: int | None) -> dict | None:
    creating = record_id is None
    fields = read_fields(
        payload,
        TODO_FIELDS if creating else {**TODO_FIELDS, "completed": boolean},
        required=("projectId", "title") if creating else (),
    )
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if "projectId" in fields:
            require_reference(connection, "career_projects", fields["projectId"], "找不到所属项目。")
        if creating:
            record_id = connection.execute(
                "INSERT INTO career_todos (project_id, title) VALUES (?, ?)",
                (fields["projectId"], fields["title"]),
            ).lastrowid
        else:
            columns = {"projectId": "project_id", "title": "title", "completed": "completed"}
            assignments = ", ".join(f"{columns[field]} = ?" for field in fields)
            connection.execute(f"UPDATE career_todos SET {assignments} WHERE id = ?", (*fields.values(), record_id))
        row = connection.execute(
            "SELECT id, project_id AS projectId, title, completed FROM career_todos WHERE id = ?", (record_id,),
        ).fetchone()
        return todo_data(row) if row else None


def project_data(row) -> dict:
    project = dict(row)
    project["actionCompleted"] = bool(project["actionCompleted"])
    return project


def save_project(path: Path, payload: dict, record_id: int | None) -> dict | None:
    fields = read_fields(payload, PROJECT_FIELDS, required=("name",) if record_id is None else ())
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if record_id is None:
            values = {"status": "planned", "delivery": "", "deadline": None, "nextStep": "", "actionDate": None}
            record_id = connection.execute(
                "INSERT INTO career_projects (name, status) VALUES (?, 'planned')", (fields["name"],),
            ).lastrowid
            action_id = None
            completed = False
        else:
            current = connection.execute(f"{PROJECT_SELECT} WHERE p.id = ?", (record_id,)).fetchone()
            if current is None:
                return None
            values = dict(current)
            action_id, completed = current["actionId"], current["actionCompleted"]
        previous = (values["nextStep"], values["actionDate"])
        values.update(fields)
        step, scheduled = values["nextStep"], values["actionDate"]
        if scheduled and not step:
            raise invalid("请填写要安排的下一步。")
        obsolete = None
        if previous != (step, scheduled):
            if action_id is not None and (completed or not scheduled):
                if not completed:
                    obsolete = action_id
                action_id = None
            if scheduled:
                if action_id is None:
                    action_id = connection.execute("""
                        INSERT INTO actions (title, scheduled_date, kind, project_id) VALUES (?, ?, 'project', ?)
                    """, (step, scheduled, record_id)).lastrowid
                else:
                    connection.execute("UPDATE actions SET title = ?, scheduled_date = ? WHERE id = ?", (
                        step, scheduled, action_id,
                    ))
        connection.execute("""
            UPDATE career_projects SET name = ?, status = ?, delivery = ?, deadline = ?,
                next_step = ?, next_action_id = ? WHERE id = ?
        """, (values["name"], values["status"], values["delivery"], values["deadline"], step, action_id, record_id))
        if obsolete is not None:
            connection.execute("DELETE FROM actions WHERE id = ?", (obsolete,))
        return project_data(connection.execute(f"{PROJECT_SELECT} WHERE p.id = ?", (record_id,)).fetchone())


def set_followup(connection, contact_id, name, scheduled, pending_id, language, previous_name=None):
    title_value = FOLLOW_UP_TITLES[language].format(name)
    if scheduled is None:
        if pending_id is not None:
            connection.execute("DELETE FROM actions WHERE id = ?", (pending_id,))
    elif pending_id is None:
        connection.execute("""
            INSERT INTO actions (title, scheduled_date, kind, contact_id) VALUES (?, ?, 'contact', ?)
        """, (title_value, scheduled, contact_id))
    else:
        connection.execute("UPDATE actions SET scheduled_date = ? WHERE id = ?", (scheduled, pending_id))
        if previous_name not in (None, name):
            # The new name reaches the to-do, unless it is one of the user's own with another title.
            connection.executemany("UPDATE actions SET title = ? WHERE id = ? AND title = ?", [
                (title_value, pending_id, followup_title.format(previous_name)) for followup_title in FOLLOW_UP_TITLES.values()
            ])


def save_contact(path: Path, payload: dict, record_id: int | None) -> dict | None:
    fields = read_fields(payload, CONTACT_FIELDS, required=("name",) if record_id is None else ())
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        previous_name = None
        if record_id is None:
            values = {"background": "", "frequency": None, "nextDate": None, "actionId": None, **fields}
            record_id = connection.execute(
                "INSERT INTO career_contacts (name, background, frequency_days) VALUES (?, ?, ?)",
                (values["name"], values["background"], values["frequency"]),
            ).lastrowid
        else:
            row = connection.execute(f"{CONTACT_SELECT} WHERE c.id = ?", (record_id,)).fetchone()
            if row is None:
                return None
            previous_name = row["name"]
            values = {**dict(row), **fields}
            connection.execute("UPDATE career_contacts SET name = ?, background = ?, frequency_days = ? WHERE id = ?", (
                values["name"], values["background"], values["frequency"], record_id,
            ))
        if "nextDate" in fields or "name" in fields:
            set_followup(connection, record_id, values["name"], values["nextDate"], values["actionId"], fields.get("language", "zh-CN"), previous_name)
        return dict(connection.execute(f"{CONTACT_SELECT} WHERE c.id = ?", (record_id,)).fetchone())


def save_communication(path: Path, payload: dict, record_id: int | None) -> dict | None:
    fields = read_fields(
        payload,
        COMMUNICATION_FIELDS if record_id is None else {key: COMMUNICATION_FIELDS[key] for key in ("contactId", "date", "notes")},
        required=("contactId", "date", "notes") if record_id is None else (),
    )
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if record_id is None:
            contact_id = fields["contactId"]
            contact = connection.execute(f"{CONTACT_SELECT} WHERE c.id = ?", (contact_id,)).fetchone()
            if contact is None:
                raise invalid("找不到联系人。")
            action_id = fields.get("actionId")
            if action_id is not None:
                action = require_reference(connection, "actions", action_id, "找不到跟进事项。")
                if action["contact_id"] != contact_id:
                    raise invalid("该跟进属于另一位联系人。")
                current = connection.execute(
                    "SELECT id FROM career_communications WHERE action_id = ?", (action_id,),
                ).fetchone()
                if current:
                    raise invalid("此跟进已有沟通记录，请打开原记录更正。")
                connection.execute("UPDATE actions SET completed = 1 WHERE id = ?", (action_id,))
            record_id = connection.execute("""
                INSERT INTO career_communications (contact_id, occurred_on, notes, action_id) VALUES (?, ?, ?, ?)
            """, (contact_id, fields["date"], fields["notes"], action_id)).lastrowid
            if "nextDate" in fields:
                pending = contact["actionId"] if contact["actionId"] != action_id else None
                set_followup(connection, contact_id, contact["name"], fields["nextDate"], pending, fields.get("language", "zh-CN"))
        else:
            row = connection.execute(f"{COMMUNICATION_SELECT} WHERE id = ?", (record_id,)).fetchone()
            if row is None:
                return None
            values = {**dict(row), **fields}
            if values["contactId"] != row["contactId"]:
                if row["actionId"] is not None:
                    raise invalid("该沟通已关联跟进事项，无法更改联系人。")
                require_reference(connection, "career_contacts", values["contactId"], "找不到联系人。")
            connection.execute("UPDATE career_communications SET contact_id = ?, occurred_on = ?, notes = ? WHERE id = ?", (
                values["contactId"], values["date"], values["notes"], record_id,
            ))
        saved = dict(connection.execute(f"{COMMUNICATION_SELECT} WHERE id = ?", (record_id,)).fetchone())
        if "nextDate" in fields:
            # The page shows the follow-up before it is saved and learns here which to-do it is.
            saved["followUpId"] = connection.execute(f"{CONTACT_SELECT} WHERE c.id = ?", (saved["contactId"],)).fetchone()["actionId"]
        return saved
