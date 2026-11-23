from contextlib import closing
from pathlib import Path

from .api_validation import identifier, invalid, read_fields
from .database import connect, find_action, require_reference


SOURCE_FIELDS = {
    "plan": ("month_goals", "month_goal_id", "monthGoalId", "找不到关联的月目标。"),
    "project": ("career_projects", "project_id", "projectId", "找不到关联的项目。"),
    "contact": ("career_contacts", "contact_id", "contactId", "找不到关联的联系人。"),
    "learning": ("learning_resources", "learning_resource_id", "resourceId", "找不到关联的学习资料。"),
    "hobby": ("hobbies", "hobby_id", "hobbyId", "找不到关联的爱好。"),
}


def link_options(path: Path) -> dict:
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN")
        actions = connection.execute("""
            SELECT id, title, scheduled_date AS date, completed
            FROM actions WHERE kind = 'temporary' ORDER BY scheduled_date DESC, id DESC
        """)
        return {
            "actions": [{**dict(row), "completed": bool(row["completed"])} for row in actions],
            "skills": [dict(row) for row in connection.execute("SELECT id, name FROM skills ORDER BY id")],
            "sources": {
                "plan": [dict(row) for row in connection.execute("""
                    SELECT id, month || ' · ' || title AS label FROM month_goals ORDER BY month DESC, id
                """)],
                "project": [dict(row) for row in connection.execute("""
                    SELECT p.id, p.name AS label, a.id AS actionId
                    FROM career_projects p LEFT JOIN actions a ON a.id = p.next_action_id AND a.completed = 0
                    ORDER BY p.id
                """)],
                "contact": [dict(row) for row in connection.execute("""
                    SELECT c.id, c.name AS label, a.id AS actionId
                    FROM career_contacts c LEFT JOIN actions a ON a.contact_id = c.id AND a.completed = 0
                    ORDER BY c.id
                """)],
                "learning": [dict(row) for row in connection.execute("""
                    SELECT r.id, d.name || ' · ' || r.name AS label FROM learning_resources r
                    JOIN learning_directions d ON d.id = r.direction_id ORDER BY d.id, r.id
                """)],
                "hobby": [dict(row) for row in connection.execute("SELECT id, name AS label FROM hobbies ORDER BY id")],
            },
        }


def source_kind(value: object) -> str:
    if value not in ("temporary", *SOURCE_FIELDS):
        raise invalid("请选择事项来源。")
    return value


def validate_link(payload: object) -> dict:
    fields = read_fields(payload, {"kind": source_kind, "sourceId": identifier}, required=("kind",))
    validate_source(fields["kind"], fields.get("sourceId"))
    return fields


def validate_source(kind: str, source_id: int | None):
    if (kind == "temporary") != (source_id is None):
        raise invalid("请选择要关联的记录。")


def save_action_link(path: Path, action_id: int, payload: dict) -> dict | None:
    fields = read_fields(
        payload, {"kind": source_kind, "sourceId": identifier, "expected": validate_link}, required=("kind",),
    )
    kind = fields["kind"]
    source_id = fields.get("sourceId")
    validate_source(kind, source_id)
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        action = find_action(connection, action_id)
        if action is None:
            return None
        old_kind = action.get("kind", "temporary")
        if old_kind == "practice":
            raise invalid("请在刻意练习中更改练习的关联。")
        old_source_id = action.get(SOURCE_FIELDS[old_kind][2]) if old_kind in SOURCE_FIELDS else None
        if (kind, source_id) == (old_kind, old_source_id):
            return action
        expected = fields.get("expected")
        if expected and (expected["kind"], expected.get("sourceId")) != (old_kind, old_source_id):
            raise invalid("事项关联已有变化，请刷新后再试。")
        if old_kind == "contact" and action["completed"]:
            raise invalid("已完成的联系人跟进将保留关联。")
        if kind in SOURCE_FIELDS:
            table, _, _, message = SOURCE_FIELDS[kind]
            source = require_reference(connection, table, source_id, message)
            if kind == "project" and source["next_action_id"]:
                next_action = find_action(connection, source["next_action_id"])
                if not next_action["completed"]:
                    raise invalid("该项目已有待完成的下一步，请先解除原关联或完成它。")
            if kind == "contact":
                if action["completed"]:
                    raise invalid("请为联系人选择一条待完成的事项。")
                if connection.execute(
                    "SELECT 1 FROM actions WHERE contact_id = ? AND completed = 0", (source_id,),
                ).fetchone():
                    raise invalid("该联系人已有待完成的跟进，请先解除原关联或完成它。")

        if old_kind == "project":
            connection.execute(
                "UPDATE career_projects SET next_action_id = NULL, next_step = '' WHERE next_action_id = ?",
                (action_id,),
            )
        columns = ", ".join(f"{column} = ?" for _, column, _, _ in SOURCE_FIELDS.values())
        references = (source_id if key == kind else None for key in SOURCE_FIELDS)
        connection.execute(f"UPDATE actions SET kind = ?, {columns} WHERE id = ?", (kind, *references, action_id))
        if kind == "project":
            connection.execute(
                "UPDATE career_projects SET next_action_id = ?, next_step = ? WHERE id = ?",
                (action_id, action["title"], source_id),
            )
        return find_action(connection, action_id)
