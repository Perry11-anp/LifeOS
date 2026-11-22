from contextlib import closing
from pathlib import Path
import sqlite3
from typing import Optional


DATABASE_FILENAME = "lifeos.sqlite3"
ACTION_TITLE_LIMIT = 200
MIGRATIONS = (
    (
        f"""
        CREATE TABLE actions (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND {ACTION_TITLE_LIMIT}),
            scheduled_date TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1))
        )
        """,
        "CREATE INDEX actions_by_date ON actions (scheduled_date)",
    ),
)


def connect(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(data_dir: Path) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    database_path = data_dir / DATABASE_FILENAME
    with closing(connect(database_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if not 0 <= version <= len(MIGRATIONS):
            raise RuntimeError(f"当前 LifeOS 无法打开版本为 {version} 的数据库。")
        for next_version, statements in enumerate(MIGRATIONS[version:], start=version + 1):
            for statement in statements:
                connection.execute(statement)
            connection.execute(f"PRAGMA user_version = {next_version}")
    return database_path


def serialize_action(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "date": row["scheduled_date"],
        "completed": bool(row["completed"]),
    }


def list_actions(database_path: Path, scheduled_date: str) -> list[dict]:
    with closing(connect(database_path)) as connection:
        rows = connection.execute(
            "SELECT * FROM actions WHERE scheduled_date = ? ORDER BY id",
            (scheduled_date,),
        )
        return [serialize_action(row) for row in rows]


def add_action(database_path: Path, title: str, scheduled_date: str) -> dict:
    with closing(connect(database_path)) as connection, connection:
        cursor = connection.execute(
            "INSERT INTO actions (title, scheduled_date) VALUES (?, ?)",
            (title, scheduled_date),
        )
        row = connection.execute("SELECT * FROM actions WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return serialize_action(row)


def update_action(
    database_path: Path,
    action_id: int,
    *,
    title: Optional[str] = None,
    completed: Optional[bool] = None,
) -> Optional[dict]:
    with closing(connect(database_path)) as connection, connection:
        connection.execute(
            """
            UPDATE actions
            SET title = COALESCE(?, title), completed = COALESCE(?, completed)
            WHERE id = ?
            """,
            (title, completed, action_id),
        )
        row = connection.execute("SELECT * FROM actions WHERE id = ?", (action_id,)).fetchone()
        return serialize_action(row) if row else None
