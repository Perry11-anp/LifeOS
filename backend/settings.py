from contextlib import closing
import json
from pathlib import Path
import re

from .api_validation import invalid
from .database import PAGE_TABLES, connect


SUMMARY_MODULES = (
    "journal", "dreams", "annual-plan", "career", "health", "wealth", "practice", "learning", "hobbies", "moments",
)
SUMMARY_KEY = "homeSummaries"
VIEW_PREFIX = "view:"
VIEW_TYPES = ("table", "board", "gallery", "list")
FIELD_NAME = re.compile(r"[a-zA-Z][a-zA-Z0-9]{0,31}")


def validate_summaries(value: object) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or item not in SUMMARY_MODULES for item in value):
        raise invalid("首页摘要选项无效。")
    if len(set(value)) != len(value):
        raise invalid("首页摘要选项重复。")
    return [module for module in SUMMARY_MODULES if module in value]


def field_name(value: object) -> bool:
    return isinstance(value, str) and FIELD_NAME.fullmatch(value) is not None


def validate_view(value: object) -> dict:
    """A database's remembered view: its layout, sort and hidden properties. Unknown fields are ignored on display."""
    if not isinstance(value, dict) or value.get("type") not in VIEW_TYPES or value.keys() - {"type", "sort", "hidden"}:
        raise invalid("视图设置无效。")
    sort, hidden = value.get("sort"), value.get("hidden", [])
    if sort is not None and not (
        isinstance(sort, dict) and sort.keys() == {"field", "descending"}
        and field_name(sort["field"]) and isinstance(sort["descending"], bool)
    ):
        raise invalid("排序设置无效。")
    if not isinstance(hidden, list) or len(hidden) > 32 or len(set(map(str, hidden))) != len(hidden) or not all(
        map(field_name, hidden)
    ):
        raise invalid("隐藏的属性无效。")
    return {"type": value["type"], "sort": sort, "hidden": hidden}


def validate_setting(key: str, value: object):
    if key == SUMMARY_KEY:
        return validate_summaries(value)
    if key.startswith(VIEW_PREFIX) and key[len(VIEW_PREFIX):] in PAGE_TABLES:
        return validate_view(value)
    raise invalid("设置项无效。")


def read_settings(path: Path) -> dict:
    with closing(connect(path)) as connection:
        stored = {key: json.loads(value) for key, value in connection.execute("SELECT key, value FROM settings")}
    return {
        "homeSummaries": stored.get(SUMMARY_KEY, list(SUMMARY_MODULES)),
        "views": {key[len(VIEW_PREFIX):]: value for key, value in stored.items() if key.startswith(VIEW_PREFIX)},
    }


def save_settings(path: Path, payload: dict) -> dict:
    views = payload.get("views", {})
    if not payload or payload.keys() - {SUMMARY_KEY, "views"} or not isinstance(views, dict):
        raise invalid("请选择要保存的设置。")
    changes = {f"{VIEW_PREFIX}{name}": view for name, view in views.items()}
    if SUMMARY_KEY in payload:
        changes[SUMMARY_KEY] = payload[SUMMARY_KEY]
    changes = {key: validate_setting(key, value) for key, value in changes.items()}
    with closing(connect(path)) as connection, connection:
        connection.executemany(
            """
            INSERT INTO settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            ((key, json.dumps(value)) for key, value in changes.items()),
        )
    return read_settings(path)
