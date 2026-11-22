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
from .planning import planning_snapshot, practice_snapshot, save_record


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


def create_action(database_path: Path, today: date, payload: dict) -> dict:
    kind = payload.get("kind", "temporary")
    if kind not in ("temporary", "plan", "practice"):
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
    fields = read_fields(fields, {field: ACTION_FIELDS[field] for field in allowed}, required=required)
    result = fields.get("result")
    default_date = today.isoformat() if result is None else result["practicedOn"]
    return add_action(
        database_path, fields["title"], fields.get("date", default_date), kind=kind,
        month_goal_id=fields.get("monthGoalId"), skill_id=fields.get("skillId"),
        difficulty=fields.get("difficulty", ""), method=fields.get("method", ""), result=result,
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
        return {"date": selected, "actions": list_actions(database_path, selected)}
    if record_id is None and resource == "planning":
        requested = query_choice(query, "year")
        if requested is None:
            year = today.year
        elif re.fullmatch(r"[0-9]{1,4}", requested):
            year = calendar_year(int(requested))
        else:
            raise invalid("请输入有效的年份。")
        return planning_snapshot(database_path, today, year)
    if record_id is None and resource == "practice":
        return practice_snapshot(database_path, today)
    raise not_found()


def write_resource(database_path: Path, today: date, path: str, method: str, payload: dict) -> dict:
    resource, record_id = resource_path(path)
    if (record_id is None) != (method == "POST"):
        raise not_found()
    if resource == "actions":
        if record_id is None:
            return create_action(database_path, today, payload)
        fields = read_fields(payload, ACTION_FIELDS)
        result = update_action(database_path, record_id, fields)
    elif resource in RECORDS:
        required = REQUIRED_FIELDS[resource] if record_id is None else ()
        fields = read_fields(payload, RECORDS[resource], required=required)
        result = save_record(database_path, resource.replace("-", "_"), fields, record_id)
    else:
        raise not_found()
    if result is None:
        raise not_found("找不到需要更正的记录。")
    return result
