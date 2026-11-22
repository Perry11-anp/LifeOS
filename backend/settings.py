from contextlib import closing
import json
from pathlib import Path

from .api_validation import invalid
from .database import connect


SUMMARY_MODULES = (
    "dreams", "annual-plan", "career", "health", "wealth", "practice", "learning", "hobbies", "moments",
)
SUMMARY_KEY = "homeSummaries"


def validate_summaries(value: object) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or item not in SUMMARY_MODULES for item in value):
        raise invalid("首页摘要选项无效。")
    if len(set(value)) != len(value):
        raise invalid("首页摘要选项重复。")
    return [module for module in SUMMARY_MODULES if module in value]


def read_settings(path: Path) -> dict:
    with closing(connect(path)) as connection:
        row = connection.execute("SELECT value FROM settings WHERE key = ?", (SUMMARY_KEY,)).fetchone()
        return {"homeSummaries": json.loads(row[0]) if row else list(SUMMARY_MODULES)}


def save_settings(path: Path, payload: dict) -> dict:
    if payload.keys() != {SUMMARY_KEY}:
        raise invalid("请选择要显示的首页摘要。")
    summaries = validate_summaries(payload[SUMMARY_KEY])
    with closing(connect(path)) as connection, connection:
        connection.execute(
            """
            INSERT INTO settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (SUMMARY_KEY, json.dumps(summaries)),
        )
    return {"homeSummaries": summaries}
