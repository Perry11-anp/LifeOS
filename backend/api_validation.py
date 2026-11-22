from datetime import date
from http import HTTPStatus
import re

from .database import ACTION_TITLE_LIMIT


MAX_RECORD_ID = 2**63 - 1


class ApiError(Exception):
    def __init__(self, status: HTTPStatus, message: str):
        super().__init__(message)
        self.status = status


def invalid(message: str) -> ApiError:
    return ApiError(HTTPStatus.BAD_REQUEST, message)


def text(value: object, name: str, maximum: int = 2000, *, required: bool = False, single_line: bool = False) -> str:
    if not isinstance(value, str):
        raise invalid(f"{name}须为文字。")
    cleaned = value.strip()
    if required and not cleaned:
        raise invalid(f"请填写{name}。")
    if len(cleaned) > maximum:
        raise invalid(f"{name}最多填写 {maximum} 个字符。")
    if "\x00" in cleaned or (single_line and ("\n" in cleaned or "\r" in cleaned)):
        raise invalid(f"{name}含有不支持的字符。")
    try:
        cleaned.encode("utf-8")
    except UnicodeEncodeError:
        raise invalid(f"{name}含有无效字符。") from None
    return cleaned


def title(value: object, name: str = "事项名称") -> str:
    return text(value, name, ACTION_TITLE_LIMIT, required=True, single_line=True)


def boolean(value: object) -> bool:
    if not isinstance(value, bool):
        raise invalid("完成状态无效。")
    return value


def identifier(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_RECORD_ID:
        raise invalid("关联编号无效。")
    return value


def calendar_date(value: object) -> str:
    if isinstance(value, str):
        try:
            if date.fromisoformat(value).isoformat() == value:
                return value
        except ValueError:
            pass
    raise invalid("请输入有效的日期。")


def calendar_year(value: object) -> int:
    if type(value) is int and 1 <= value <= 9999:
        return value
    raise invalid("请输入有效的年份。")


def calendar_month(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", value):
        raise invalid("请输入有效的月份。")
    calendar_year(int(value[:4]))
    return value


def quantity(value: object, *, positive: bool = False):
    if type(value) not in (int, float) or not (0 <= value <= 2**53 - 1) or (positive and value == 0):
        raise invalid("目标数量或已达成值无效。")
    return value


def nullable(validator):
    def validate(value):
        return None if value is None else validator(value)

    return validate


def read_fields(payload: object, validators: dict, required=()) -> dict:
    if not isinstance(payload, dict) or not payload or payload.keys() - validators.keys():
        raise invalid("请求内容无效。")
    if set(required) - payload.keys():
        raise invalid("请填写必填内容。")
    return {field: validators[field](value) for field, value in payload.items()}
