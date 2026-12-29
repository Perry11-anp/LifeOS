from datetime import date
from functools import partial
from http import HTTPStatus
from pathlib import Path
import re
from urllib.parse import parse_qs

from .api_validation import (
    MAX_RECORD_ID,
    ApiError,
    boolean,
    calendar_date,
    calendar_month,
    calendar_year,
    identifier,
    invalid,
    nullable,
    quantity,
    read_fields,
    text,
    title,
)
from .database import add_action, get_action, list_actions, update_action
from .action_links import link_options, save_action_link
from .career import career_snapshot, delete_career_record, save_communication, save_contact, save_project, save_project_todo
from .health import day_activities, delete_health_record, health_snapshot, save_health_record, save_occurrence, save_schedule
from .library import delete_library_record, journal_summary, library_snapshot, save_library_record
from .planning import delete_planning_record, planning_snapshot, practice_snapshot, save_record
from .wealth import delete_wealth_record, month_end_review, save_cash_flow, save_item, save_review, wealth_snapshot, wealth_summary


RECORDS = {
    "dreams": {
        "title": partial(title, name="理想名称"),
        "reason": partial(text, name="重要原因"),
        "criteria": partial(text, name="实现标准"),
        "targetDate": nullable(calendar_date),
    },
    "annual-goals": {
        "year": calendar_year,
        "dreamId": nullable(identifier),
        "title": partial(title, name="年度目标名称"),
        "criteria": partial(text, name="达成标准"),
        "priority": partial(text, name="优先级", maximum=50, single_line=True),
        "unit": nullable(partial(text, name="成果单位", maximum=50, required=True, single_line=True)),
        "target": nullable(partial(quantity, positive=True)),
        "achieved": nullable(quantity),
        "progress": partial(text, name="阶段成果"),
        "completed": boolean,
    },
    "month-goals": {
        "annualGoalId": identifier,
        "month": calendar_month,
        "title": partial(title, name="月目标名称"),
        "expected": partial(text, name="预期成果"),
        "review": partial(text, name="月度回顾"),
    },
    "skills": {"name": partial(title, name="技能名称")},
}
REQUIRED_FIELDS = {
    "dreams": ("title",),
    "annual-goals": ("title", "year"),
    "month-goals": ("title", "annualGoalId", "month"),
    "skills": ("name",),
}
CAREER_WRITES = {
    "career-projects": save_project,
    "career-todos": save_project_todo,
    "career-contacts": save_contact,
    "career-communications": save_communication,
}
HEALTH_WRITES = {"health-records": save_health_record, "health-schedules": save_schedule}
LIBRARY_WRITES = {"learning-directions", "learning-resources", "hobbies", "hobby-entries", "moments", "journal-entries"}
DELETE_HANDLERS = {
    **dict.fromkeys(("actions", *RECORDS), delete_planning_record),
    **dict.fromkeys(CAREER_WRITES, delete_career_record),
    **dict.fromkeys(HEALTH_WRITES, delete_health_record),
    **dict.fromkeys(("attachments", *LIBRARY_WRITES), delete_library_record),
    "wealth-items": delete_wealth_record,
}


def practice_minutes(value: object) -> int:
    if type(value) is not int or not 1 <= value <= 1440:
        raise invalid("实际时长须为 1 至 1440 的整数分钟。")
    return value


def practice_result(value: object) -> dict:
    fields = read_fields(value, {
        "minutes": practice_minutes,
        "feedback": partial(text, name="反馈"),
        "nextStep": partial(text, name="下次改进点"),
        "practicedOn": calendar_date,
    }, required=("minutes", "practicedOn"))
    return {"feedback": "", "nextStep": "", **fields}


ACTION_FIELDS = {
    "title": title,
    "date": calendar_date,
    "monthGoalId": nullable(identifier),
    "skillId": identifier,
    "difficulty": partial(text, name="练习难点", maximum=200, single_line=True),
    "method": partial(text, name="练习方法"),
    "result": practice_result,
    "completed": boolean,
}


def query_choice(query: str, key: str):
    values = parse_qs(query, keep_blank_values=True).get(key)
    if values is None:
        return None
    if len(values) != 1:
        raise invalid("每次只能查询一个日期或年份。")
    return values[0]


def not_found(message="找不到请求的数据。") -> ApiError:
    return ApiError(HTTPStatus.NOT_FOUND, message)


def query_year(query: str, today: date) -> int:
    requested = query_choice(query, "year")
    if requested is None:
        return today.year
    if re.fullmatch(r"[0-9]{1,4}", requested):
        return calendar_year(int(requested))
    raise invalid("请输入有效的年份。")


def create_action(database_path: Path, today: date, payload: dict) -> dict:
    kind = payload.get("kind", "temporary")
    if kind not in ("temporary", "plan", "practice", "learning", "hobby"):
        raise invalid("事项来源无效。")

    fields = payload.copy()
    fields.pop("kind", None)
    allowed = {"title"}
    required = {"title"}
    if kind in ("plan", "practice"):
        allowed.update(("date", "monthGoalId"))
    if kind == "practice":
        allowed.update(("skillId", "difficulty", "method", "result"))
        required.add("skillId")
    validators = {field: ACTION_FIELDS[field] for field in allowed}
    source_field = {"learning": "resourceId", "hobby": "hobbyId"}.get(kind)
    if source_field:
        validators.update({source_field: identifier, "date": calendar_date})
        required.update((source_field, "date"))
    fields = read_fields(fields, validators, required=required)
    result = fields.get("result")
    default_date = today.isoformat() if result is None else result["practicedOn"]
    return add_action(
        database_path, fields["title"], fields.get("date", default_date), kind=kind,
        month_goal_id=fields.get("monthGoalId"), skill_id=fields.get("skillId"),
        difficulty=fields.get("difficulty", ""), method=fields.get("method", ""), result=result,
        resource_id=fields.get("resourceId"), hobby_id=fields.get("hobbyId"),
    )


def resource_path(path: str):
    match = re.fullmatch(r"/api/([a-z-]+)(?:/([1-9][0-9]{0,18}))?", path)
    if not match:
        raise not_found()
    resource, number = match.groups()
    record_id = int(number) if number else None
    if record_id is not None and record_id > MAX_RECORD_ID:
        raise not_found()
    return resource, record_id


def read_resource(database_path: Path, today: date, path: str, query: str) -> dict:
    resource, record_id = resource_path(path)
    if resource == "actions":
        if record_id is not None:
            action = get_action(database_path, record_id)
            if action is None:
                raise not_found("找不到该事项。")
            return action
        requested = query_choice(query, "date")
        selected = today.isoformat() if requested is None else calendar_date(requested)
        result = {"today": today.isoformat(), "date": selected, "actions": list_actions(database_path, selected)}
        review = month_end_review(database_path, today) if selected == today.isoformat() else None
        if review is not None:
            result["wealthReview"] = review
        activities = day_activities(database_path, date.fromisoformat(selected))
        if activities:
            result["healthActivities"] = activities
        return result
    if record_id is None:
        if resource == "action-links":
            return link_options(database_path)
        if resource == "planning":
            return planning_snapshot(database_path, today, query_year(query, today))
        if resource == "practice":
            return practice_snapshot(database_path, today)
        if resource == "wealth":
            return wealth_snapshot(database_path, today, query_year(query, today))
        if resource == "wealth-summary":
            return wealth_summary(database_path)
        if resource == "career":
            return career_snapshot(database_path, today)
        if resource == "health-records":
            requested = query_choice(query, "date")
            selected = today if requested is None else date.fromisoformat(calendar_date(requested))
            return health_snapshot(database_path, today, selected)
        if resource in ("learning", "hobbies", "moments", "journal"):
            return library_snapshot(database_path, today, resource)
        if resource == "journal-summary":
            return journal_summary(database_path, today)
    raise not_found()


def write_resource(database_path: Path, today: date, path: str, method: str, payload: dict) -> dict:
    resource, record_id = resource_path(path)
    if method == "PATCH" and record_id is None:
        if resource == "wealth-cash-flow":
            return save_cash_flow(database_path, payload)
        if resource == "wealth-review":
            return save_review(database_path, payload)
        if resource == "health-occurrence":
            return save_occurrence(database_path, payload)
    if (record_id is None) != (method == "POST"):
        raise not_found()
    if resource == "actions":
        if record_id is None:
            return create_action(database_path, today, payload)
        fields = read_fields(payload, ACTION_FIELDS)
        result = update_action(database_path, record_id, fields)
    elif resource == "action-links" and record_id is not None:
        result = save_action_link(database_path, record_id, payload)
    elif resource == "wealth-items":
        result = save_item(database_path, payload, record_id)
    elif resource in CAREER_WRITES:
        result = CAREER_WRITES[resource](database_path, payload, record_id)
    elif resource in HEALTH_WRITES:
        result = HEALTH_WRITES[resource](database_path, payload, record_id)
    elif resource in LIBRARY_WRITES:
        result = save_library_record(database_path, resource, payload, record_id)
    elif resource in RECORDS:
        required = REQUIRED_FIELDS[resource] if record_id is None else ()
        fields = read_fields(payload, RECORDS[resource], required=required)
        result = save_record(database_path, resource.replace("-", "_"), fields, record_id)
    else:
        raise not_found()
    if result is None:
        raise not_found("找不到需要更正的记录。")
    return result


def delete_resource(database_path: Path, path: str) -> dict:
    resource, record_id = resource_path(path)
    handler = DELETE_HANDLERS.get(resource)
    if record_id is None or handler is None:
        raise not_found()
    if not handler(database_path, resource, record_id):
        raise not_found("找不到需要删除的记录。")
    return {"deleted": True}
