from contextlib import closing
from datetime import date, timedelta
from http import HTTPStatus
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
from urllib.parse import parse_qs

from .api_validation import MAX_RECORD_ID, ApiError, calendar_date, identifier, invalid, nullable, read_fields
from .database import PAGE_TABLES, connect
from .library import MAX_IMAGE_BYTES, decode_image, image_type


MODULE_PAGES = ("home", "dreams", "annual-plan", "career", "health", "wealth", "practice", "learning", "hobbies", "moments")
MAX_BODY_BYTES = 512 * 1024
MAX_BODY_DEPTH = 24
ORPHAN_GRACE = timedelta(days=30)
PAGE_PATH = re.compile(r"/api/pages(?:/([a-z-]{1,32}(?::[1-9][0-9]{0,18})?)(/images)?)?")
ATTACHMENT_SRC = re.compile(r"/api/attachments/([1-9][0-9]{0,18})")
CALLOUT_COLORS = ("gray", "brown", "orange", "yellow", "green", "blue", "purple", "pink", "red")
LINK_PREFIXES = ("https://", "http://", "mailto:", "tel:", "#", "/")


def optional_text(limit: int):
    return lambda value: value is None or isinstance(value, str) and len(value) <= limit and "\x00" not in value


def one_of(*choices):
    return lambda value: value in choices


def valid_icon(value: object) -> bool:
    return isinstance(value, str) and (value == "" or len(value) <= 16 and not value.isascii() and all(
        unicodedata.category(character) not in ("Cc", "Zl", "Zp", "Zs") for character in value
    ))


# The body is TipTap JSON. Only these nodes, marks and attributes are stored; the editor renders nothing else.
NODES = {
    **dict.fromkeys((
        "doc", "paragraph", "text", "hardBreak", "horizontalRule", "blockquote", "bulletList", "listItem",
        "taskList", "details", "detailsSummary", "detailsContent",
    ), {}),
    "heading": {"level": one_of(1, 2, 3)},
    "orderedList": {
        "start": lambda value: type(value) is int and 0 <= value <= 99_999, "type": one_of(None, "1", "a", "A", "i", "I"),
    },
    "taskItem": {"checked": one_of(True, False)},
    "codeBlock": {"language": optional_text(40)},
    "callout": {"emoji": valid_icon, "color": one_of(*CALLOUT_COLORS)},
    "image": {
        "src": lambda value: isinstance(value, str) and ATTACHMENT_SRC.fullmatch(value) is not None,
        "alt": optional_text(200), "title": optional_text(200), "width": one_of(None), "height": one_of(None),
    },
}
MARKS = {
    **dict.fromkeys(("bold", "italic", "strike", "underline", "code"), {}),
    "link": {
        "href": lambda value: isinstance(value, str) and len(value) <= 2048 and value.startswith(LINK_PREFIXES),
        "target": one_of(None, "_blank"), "rel": optional_text(100), "class": one_of(None), "title": optional_text(200),
    },
}


def require(condition: bool):
    if not condition:
        raise invalid("正文含有不支持的内容，请删除后重试。")


def valid_attributes(item: dict, specs: dict) -> bool:
    attributes = item.get("attrs", {})
    return isinstance(attributes, dict) and attributes.keys() <= specs.keys() and all(
        specs[name](value) for name, value in attributes.items()
    )


def body_images(node: object, depth: int = 0) -> set[int]:
    """Validates a body node and returns the attachments its images show."""
    require(isinstance(node, dict) and depth <= MAX_BODY_DEPTH and node.get("type") in NODES)
    kind = node["type"]
    require(node.keys() <= {"type", "attrs", "content", "marks", "text"} and valid_attributes(node, NODES[kind]))
    require((kind == "text") == ("text" in node) and (kind != "text" or isinstance(node["text"], str) and node["text"]))
    marks, content = node.get("marks", []), node.get("content", [])
    require(isinstance(marks, list) and all(
        isinstance(mark, dict) and mark.keys() <= {"type", "attrs"} and mark.get("type") in MARKS
        and valid_attributes(mark, MARKS[mark["type"]]) for mark in marks
    ))
    require(isinstance(content, list) and (kind != "image" or "src" in node.get("attrs", {})))
    images = {int(ATTACHMENT_SRC.fullmatch(node["attrs"]["src"])[1])} if kind == "image" else set()
    for child in content:
        images |= body_images(child, depth + 1)
    return images


def validate_body(value: object) -> tuple[str | None, set[int]]:
    if value is None:
        return None, set()
    require(isinstance(value, dict) and value.get("type") == "doc")
    images = body_images(value)
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > MAX_BODY_BYTES:
        raise invalid("正文最多保存 512 KB，请拆分到其他页面。")
    return encoded, images


def not_found() -> ApiError:
    return ApiError(HTTPStatus.NOT_FOUND, "找不到这个页面。")


def page_record(connection: sqlite3.Connection, key: str):
    """Returns the table and id behind a record page, or None for a module page; unknown keys are not found."""
    if key in MODULE_PAGES:
        return None
    resource, _, number = key.partition(":")
    if resource not in PAGE_TABLES or not number or int(number) > MAX_RECORD_ID:
        raise not_found()
    table = PAGE_TABLES[resource]
    if connection.execute(f"SELECT 1 FROM {table} WHERE id = ?", (int(number),)).fetchone() is None:
        raise not_found()
    return table, int(number)


def serialize(key: str, row) -> dict:
    return {
        "key": key, "icon": row["icon"] if row else "", "coverId": row["cover_id"] if row else None,
        "body": json.loads(row["body"]) if row and row["body"] else None,
    }


def read_page(path: Path, key: str) -> dict:
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN")
        page_record(connection, key)
        return serialize(key, connection.execute("SELECT * FROM pages WHERE page_key = ?", (key,)).fetchone())


def read_collection_pages(path: Path, collection: str) -> dict:
    """Icons and covers of a collection's record pages, for galleries and lists."""
    if collection not in PAGE_TABLES:
        raise not_found()
    prefix = f"{collection}:"
    with closing(connect(path)) as connection:
        rows = connection.execute("""
            SELECT page_key, icon, cover_id FROM pages
            WHERE substr(page_key, 1, ?) = ? AND (icon <> '' OR cover_id IS NOT NULL)
        """, (len(prefix), prefix))
        return {row["page_key"][len(prefix):]: {"icon": row["icon"], "coverId": row["cover_id"]} for row in rows}


def save_page(path: Path, today: date, key: str, payload: dict) -> dict:
    fields = read_fields(payload, {"icon": lambda value: value, "coverId": nullable(identifier), "body": validate_body})
    if "icon" in fields and not valid_icon(fields["icon"]):
        raise invalid("图标须为一个 emoji。")
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        page_record(connection, key)
        connection.execute("INSERT OR IGNORE INTO pages (page_key) VALUES (?)", (key,))
        previous = connection.execute("SELECT * FROM pages WHERE page_key = ?", (key,)).fetchone()
        owned = {row[0] for row in connection.execute(
            "SELECT attachment_id FROM page_attachments WHERE page_key = ?", (key,),
        )}
        body, images = fields.get("body", (previous["body"], None))
        cover = fields.get("coverId", previous["cover_id"])
        if cover is not None and cover not in owned or images is not None and not images <= owned:
            raise invalid("图片已失效，请重新上传。")
        connection.execute(
            "UPDATE pages SET icon = ?, cover_id = ?, body = ? WHERE page_key = ?",
            (fields.get("icon", previous["icon"]), cover, body, key),
        )
        if previous["cover_id"] not in (None, cover):
            # A replaced or removed cover has no undo, so it goes at once.
            connection.execute("DELETE FROM page_attachments WHERE attachment_id = ?", (previous["cover_id"],))
        if images is not None:
            collect_orphans(connection, key, images | {cover}, today)
        return serialize(key, connection.execute("SELECT * FROM pages WHERE page_key = ?", (key,)).fetchone())


def collect_orphans(connection: sqlite3.Connection, key: str, referenced: set, today: date):
    """Marks body images that left the body and deletes those gone for longer than the grace period."""
    marks = [(None if row[0] in referenced else today.isoformat(), row[0]) for row in connection.execute(
        "SELECT attachment_id FROM page_attachments WHERE page_key = ?", (key,),
    )]
    connection.executemany(
        "UPDATE page_attachments SET orphaned_on = CASE WHEN ? IS NULL THEN NULL ELSE coalesce(orphaned_on, ?) END "
        "WHERE attachment_id = ?",
        ((mark, mark, attachment) for mark, attachment in marks),
    )
    connection.execute(
        "DELETE FROM page_attachments WHERE page_key = ? AND orphaned_on < ?",
        (key, (today - ORPHAN_GRACE).isoformat()),
    )


def add_page_image(path: Path, key: str, payload: dict) -> dict:
    name, media_type, content, digest = decode_image(payload)
    with closing(connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        page_record(connection, key)
        connection.execute("INSERT OR IGNORE INTO pages (page_key) VALUES (?)", (key,))
        attachment = connection.execute(
            "INSERT INTO attachments (name, media_type, content, sha256) VALUES (?, ?, ?, ?)",
            (name, media_type, content, digest),
        ).lastrowid
        connection.execute("INSERT INTO page_attachments (attachment_id, page_key) VALUES (?, ?)", (attachment, key))
        return {"id": attachment, "src": f"/api/attachments/{attachment}"}


def check_stored_pages(connection: sqlite3.Connection):
    """Raises ApiError or ValueError when a stored page or page image is invalid, as in a damaged backup."""
    owned = {}
    for attachment, key, orphaned_on, content, media_type in connection.execute("""
        SELECT p.attachment_id, p.page_key, p.orphaned_on, a.content, a.media_type
        FROM page_attachments AS p JOIN attachments AS a ON a.id = p.attachment_id
    """):
        if orphaned_on is not None:
            calendar_date(orphaned_on)
        if len(content) > MAX_IMAGE_BYTES or image_type(content) != media_type:
            raise ValueError("invalid page image")
        owned.setdefault(key, set()).add(attachment)
    for row in connection.execute("SELECT * FROM pages"):
        key = row["page_key"]
        page_record(connection, key)
        images = validate_body(json.loads(row["body"]))[1] if row["body"] is not None else set()
        if not valid_icon(row["icon"]) or not (images | {row["cover_id"]}) - {None} <= owned.get(key, set()):
            raise ValueError("invalid page")


def page_request(path: Path, today: date, method: str, target: str, query: str, payload: dict | None):
    match = PAGE_PATH.fullmatch(target)
    if match is None:
        raise not_found()
    key, images = match.groups()
    if key is None and method in ("GET", "HEAD"):
        collections = parse_qs(query).get("collection", [])
        if len(collections) != 1:
            raise not_found()
        return HTTPStatus.OK, read_collection_pages(path, collections[0])
    if key is not None and images is None and method in ("GET", "HEAD"):
        return HTTPStatus.OK, read_page(path, key)
    if key is not None and images is None and method == "PATCH":
        return HTTPStatus.OK, save_page(path, today, key, payload)
    if key is not None and images is not None and method == "POST":
        return HTTPStatus.CREATED, add_page_image(path, key, payload)
    raise not_found()
