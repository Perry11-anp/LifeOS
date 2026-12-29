from contextlib import closing
from pathlib import Path
import sqlite3
from typing import Optional


DATABASE_FILENAME = "lifeos.sqlite3"
ACTION_TITLE_LIMIT = 200
WEALTH_AMOUNT_LIMIT = 999_999_999_999
WEALTH_MONTH_CHECK = "month GLOB '[0-9][0-9][0-9][0-9]-[01][0-9]' AND substr(month, 1, 4) <> '0000' AND substr(month, 6) BETWEEN '01' AND '12'"
# Records that open as pages, keyed by their API resource. Frozen with migration 11, which deletes a record's page
# with the record; a later migration that adds a table adds its own trigger.
PAGE_TABLES = {
    "dreams": "dreams", "annual-goals": "annual_goals", "month-goals": "month_goals", "skills": "skills",
    "career-projects": "career_projects", "career-contacts": "career_contacts",
    "learning-directions": "learning_directions", "learning-resources": "learning_resources",
    "hobbies": "hobbies", "hobby-entries": "hobby_entries", "moments": "moments",
}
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
    (
        """
        CREATE TABLE dreams (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT '',
            criteria TEXT NOT NULL DEFAULT '',
            target_date TEXT
        )
        """,
        """
        CREATE TABLE annual_goals (
            id INTEGER PRIMARY KEY,
            year INTEGER NOT NULL CHECK (year BETWEEN 1 AND 9999),
            dream_id INTEGER REFERENCES dreams(id),
            title TEXT NOT NULL,
            criteria TEXT NOT NULL DEFAULT '',
            unit TEXT,
            target REAL,
            achieved REAL,
            progress TEXT NOT NULL DEFAULT '',
            completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1)),
            CHECK (
                (unit IS NULL AND target IS NULL AND achieved IS NULL)
                OR (unit IS NOT NULL AND target IS NOT NULL AND target > 0 AND achieved IS NOT NULL AND achieved >= 0)
            )
        )
        """,
        "CREATE INDEX annual_goals_by_year ON annual_goals (year)",
        "CREATE INDEX annual_goals_by_dream ON annual_goals (dream_id)",
        """
        CREATE TABLE month_goals (
            id INTEGER PRIMARY KEY,
            annual_goal_id INTEGER NOT NULL REFERENCES annual_goals(id),
            month TEXT NOT NULL,
            title TEXT NOT NULL,
            expected TEXT NOT NULL DEFAULT '',
            review TEXT NOT NULL DEFAULT ''
        )
        """,
        "CREATE INDEX month_goals_by_annual_goal ON month_goals (annual_goal_id)",
        "CREATE TABLE skills (id INTEGER PRIMARY KEY, name TEXT NOT NULL)",
        "ALTER TABLE actions ADD COLUMN kind TEXT NOT NULL DEFAULT 'temporary'",
        "ALTER TABLE actions ADD COLUMN month_goal_id INTEGER REFERENCES month_goals(id)",
        "ALTER TABLE actions ADD COLUMN skill_id INTEGER REFERENCES skills(id)",
        "ALTER TABLE actions ADD COLUMN difficulty TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE actions ADD COLUMN method TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE actions ADD COLUMN is_scheduled INTEGER NOT NULL DEFAULT 1 CHECK (is_scheduled IN (0, 1))",
        "CREATE INDEX actions_by_month_goal ON actions (month_goal_id)",
        "CREATE INDEX actions_by_kind ON actions (kind)",
        """
        CREATE TABLE practice_results (
            action_id INTEGER PRIMARY KEY REFERENCES actions(id) ON DELETE CASCADE,
            minutes INTEGER NOT NULL CHECK (minutes BETWEEN 1 AND 1440),
            feedback TEXT NOT NULL DEFAULT '',
            next_step TEXT NOT NULL DEFAULT '',
            practiced_on TEXT NOT NULL
        )
        """,
    ),
    (
        """
        CREATE TABLE settings (
            key TEXT PRIMARY KEY NOT NULL,
            value TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE attachments (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            media_type TEXT NOT NULL,
            content BLOB NOT NULL CHECK (typeof(content) = 'blob' AND length(content) > 0),
            sha256 TEXT NOT NULL CHECK (length(sha256) = 64)
        )
        """,
    ),
    (
        f"""
        CREATE TABLE wealth_cash_flow (
            month TEXT PRIMARY KEY NOT NULL CHECK ({WEALTH_MONTH_CHECK}),
            income INTEGER CHECK (typeof(income) = 'integer' AND income BETWEEN 0 AND {WEALTH_AMOUNT_LIMIT} OR income IS NULL),
            expenses INTEGER CHECK (typeof(expenses) = 'integer' AND expenses BETWEEN 0 AND {WEALTH_AMOUNT_LIMIT} OR expenses IS NULL),
            CHECK (income IS NOT NULL OR expenses IS NOT NULL)
        )
        """,
        """
        CREATE TABLE wealth_items (
            id INTEGER PRIMARY KEY CHECK (id BETWEEN 1 AND 1000),
            name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
            kind TEXT NOT NULL CHECK (kind IN ('asset', 'liability')),
            UNIQUE (kind, name)
        )
        """,
        f"""
        CREATE TABLE wealth_reviews (
            month TEXT NOT NULL CHECK ({WEALTH_MONTH_CHECK}),
            stage TEXT NOT NULL CHECK (stage IN ('draft', 'confirmed')),
            PRIMARY KEY (month, stage)
        )
        """,
        f"""
        CREATE TABLE wealth_balances (
            month TEXT NOT NULL,
            stage TEXT NOT NULL,
            item_id INTEGER NOT NULL REFERENCES wealth_items(id),
            amount INTEGER NOT NULL CHECK (typeof(amount) = 'integer' AND amount BETWEEN 0 AND {WEALTH_AMOUNT_LIMIT}),
            PRIMARY KEY (month, stage, item_id),
            FOREIGN KEY (month, stage) REFERENCES wealth_reviews (month, stage) ON DELETE CASCADE
        )
        """,
    ),
    (
        """
        CREATE TABLE career_projects (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('planned', 'active', 'completed')),
            delivery TEXT NOT NULL DEFAULT '',
            deadline TEXT,
            next_step TEXT NOT NULL DEFAULT '',
            next_action_id INTEGER REFERENCES actions(id)
        )
        """,
        """
        CREATE TABLE career_contacts (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            background TEXT NOT NULL DEFAULT '',
            frequency_days INTEGER CHECK (frequency_days BETWEEN 1 AND 3650)
        )
        """,
        """
        CREATE TABLE career_communications (
            id INTEGER PRIMARY KEY,
            contact_id INTEGER NOT NULL REFERENCES career_contacts(id),
            occurred_on TEXT NOT NULL,
            notes TEXT NOT NULL,
            action_id INTEGER UNIQUE REFERENCES actions(id)
        )
        """,
        "CREATE INDEX career_communications_by_contact ON career_communications (contact_id, occurred_on DESC, id DESC)",
        "ALTER TABLE actions ADD COLUMN project_id INTEGER REFERENCES career_projects(id)",
        "ALTER TABLE actions ADD COLUMN contact_id INTEGER REFERENCES career_contacts(id)",
        "CREATE INDEX actions_by_project ON actions (project_id) WHERE project_id IS NOT NULL",
        "CREATE UNIQUE INDEX pending_action_by_contact ON actions (contact_id) WHERE contact_id IS NOT NULL AND completed = 0",
    ),
    (
        """
        CREATE TABLE health_records (
            id INTEGER PRIMARY KEY,
            recorded_on TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN ('weight', 'sleep', 'exercise')),
            name TEXT NOT NULL DEFAULT '',
            value INTEGER NOT NULL CHECK (
                typeof(value) = 'integer' AND value BETWEEN 1 AND CASE kind WHEN 'weight' THEN 100000 ELSE 1440 END
            ),
            CHECK ((kind = 'exercise' AND name <> '') OR (kind <> 'exercise' AND name = ''))
        )
        """,
        "CREATE INDEX health_records_by_date ON health_records (recorded_on DESC, id DESC)",
        """
        CREATE TABLE health_schedules (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            starts_on TEXT NOT NULL,
            interval_days INTEGER NOT NULL CHECK (interval_days IN (0, 1, 7)),
            ends_on TEXT,
            CHECK (ends_on IS NULL OR ends_on >= starts_on)
        )
        """,
        """
        CREATE TABLE health_occurrences (
            schedule_id INTEGER NOT NULL REFERENCES health_schedules(id),
            original_date TEXT NOT NULL,
            scheduled_date TEXT NOT NULL,
            performed_on TEXT,
            minutes INTEGER CHECK (typeof(minutes) = 'integer' AND minutes BETWEEN 1 AND 1440 OR minutes IS NULL),
            CHECK ((minutes IS NULL) = (performed_on IS NULL)),
            PRIMARY KEY (schedule_id, original_date)
        )
        """,
        "CREATE INDEX health_occurrences_by_date ON health_occurrences (scheduled_date)",
    ),
    (
        """
        CREATE TABLE learning_directions (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE learning_resources (
            id INTEGER PRIMARY KEY,
            direction_id INTEGER NOT NULL REFERENCES learning_directions(id),
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN ('book', 'course', 'other')),
            status TEXT NOT NULL CHECK (status IN ('planned', 'active', 'completed')),
            notes TEXT NOT NULL DEFAULT '',
            application TEXT NOT NULL DEFAULT ''
        )
        """,
        "CREATE INDEX learning_resources_by_direction ON learning_resources (direction_id)",
        """
        CREATE TABLE hobbies (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE hobby_entries (
            id INTEGER PRIMARY KEY,
            hobby_id INTEGER NOT NULL REFERENCES hobbies(id),
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN ('activity', 'work')),
            occurred_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            location TEXT NOT NULL DEFAULT '',
            rating INTEGER CHECK (rating BETWEEN 1 AND 10),
            attachment_id INTEGER UNIQUE REFERENCES attachments(id)
        )
        """,
        "CREATE INDEX hobby_entries_by_hobby ON hobby_entries (hobby_id, occurred_on DESC, id DESC)",
        """
        CREATE TABLE moments (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            year INTEGER NOT NULL CHECK (year BETWEEN 1 AND 9999),
            occurred_on TEXT,
            significance TEXT NOT NULL DEFAULT '',
            annual_goal_id INTEGER REFERENCES annual_goals(id),
            CHECK (occurred_on IS NULL OR substr(occurred_on, 1, 4) = printf('%04d', year))
        )
        """,
        "CREATE INDEX moments_by_year ON moments (year DESC, occurred_on DESC, id DESC)",
        "ALTER TABLE actions ADD COLUMN learning_resource_id INTEGER REFERENCES learning_resources(id)",
        "ALTER TABLE actions ADD COLUMN hobby_id INTEGER REFERENCES hobbies(id)",
        "CREATE INDEX actions_by_learning ON actions (learning_resource_id) WHERE learning_resource_id IS NOT NULL",
        "CREATE INDEX actions_by_hobby ON actions (hobby_id) WHERE hobby_id IS NOT NULL",
    ),
    ("ALTER TABLE annual_goals ADD COLUMN priority TEXT NOT NULL DEFAULT '' CHECK (length(priority) <= 50)",),
    (
        """
        CREATE TABLE career_todos (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES career_projects(id),
            title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
            completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1))
        )
        """,
        "CREATE INDEX career_todos_by_project ON career_todos (project_id, id)",
    ),
    (
        """
        ALTER TABLE health_occurrences ADD COLUMN cancelled INTEGER NOT NULL DEFAULT 0
        CHECK (cancelled IN (0, 1) AND (cancelled = 0 OR performed_on IS NULL))
        """,
    ),
    (
        # A page adds an icon, a cover and a free body to a module or a record. Its images belong to it alone and
        # are deleted with it; an image left out of the body stays for a grace period so undo can bring it back.
        """
        CREATE TABLE pages (
            page_key TEXT PRIMARY KEY NOT NULL CHECK (length(page_key) BETWEEN 1 AND 64),
            icon TEXT NOT NULL DEFAULT '' CHECK (length(icon) <= 16),
            cover_id INTEGER REFERENCES attachments(id) ON DELETE SET NULL,
            body TEXT
        )
        """,
        """
        CREATE TABLE page_attachments (
            attachment_id INTEGER PRIMARY KEY REFERENCES attachments(id) ON DELETE CASCADE,
            page_key TEXT NOT NULL REFERENCES pages(page_key) ON DELETE CASCADE,
            orphaned_on TEXT
        )
        """,
        "CREATE INDEX page_attachments_by_page ON page_attachments (page_key)",
        """
        CREATE TRIGGER page_attachment_removed AFTER DELETE ON page_attachments
        BEGIN DELETE FROM attachments WHERE id = old.attachment_id; END
        """,
        *(
            f"""
            CREATE TRIGGER {table}_page_removed AFTER DELETE ON {table}
            BEGIN DELETE FROM pages WHERE page_key = '{resource}:' || old.id; END
            """
            for resource, table in PAGE_TABLES.items()
        ),
    ),
    (
        """
        CREATE TABLE journal_entries (
            id INTEGER PRIMARY KEY,
            occurred_on TEXT NOT NULL UNIQUE,
            feeling TEXT NOT NULL DEFAULT '',
            wins TEXT NOT NULL DEFAULT '',
            event TEXT NOT NULL DEFAULT '',
            emotion TEXT NOT NULL DEFAULT '',
            need TEXT NOT NULL DEFAULT '',
            hope TEXT NOT NULL DEFAULT '',
            other TEXT NOT NULL DEFAULT ''
        )
        """,
        # Boards chosen before the journal existed could not name it; it starts out shown, like every board.
        "UPDATE settings SET value = json_insert(value, '$[#]', 'journal') WHERE key = 'homeSummaries'",
    ),
)

ACTION_SELECT = """
    SELECT a.*, annual.year AS goal_year, result.minutes, result.feedback, result.next_step, result.practiced_on
    FROM actions AS a
    LEFT JOIN month_goals AS month ON month.id = a.month_goal_id
    LEFT JOIN annual_goals AS annual ON annual.id = month.annual_goal_id
    LEFT JOIN practice_results AS result ON result.action_id = a.id
"""
ACTION_COLUMNS = {
    "title": "title",
    "date": "scheduled_date",
    "completed": "completed",
    "monthGoalId": "month_goal_id",
    "skillId": "skill_id",
    "difficulty": "difficulty",
    "method": "method",
}


class RecordValidationError(ValueError):
    pass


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
        migrate(connection)
    return database_path


def migrate(connection: sqlite3.Connection, target_version: Optional[int] = None):
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if target_version is None:
        target_version = len(MIGRATIONS)
    if not 0 <= version <= target_version <= len(MIGRATIONS):
        raise RuntimeError(f"当前 LifeOS 无法打开版本为 {version} 的数据库。")
    for next_version, statements in enumerate(MIGRATIONS[version:target_version], start=version + 1):
        for statement in statements:
            connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {next_version}")


def serialize_action(row: sqlite3.Row) -> dict:
    action = {
        "id": row["id"],
        "title": row["title"],
        "date": row["scheduled_date"],
        "completed": bool(row["completed"]),
    }
    if row["kind"] != "temporary":
        action["kind"] = row["kind"]
    if row["kind"] in ("plan", "practice"):
        action.update(monthGoalId=row["month_goal_id"], annualYear=row["goal_year"])
    if row["kind"] == "project":
        action["projectId"] = row["project_id"]
    if row["kind"] == "contact":
        action["contactId"] = row["contact_id"]
    if row["kind"] == "learning":
        action["resourceId"] = row["learning_resource_id"]
    if row["kind"] == "hobby":
        action["hobbyId"] = row["hobby_id"]
    if row["kind"] == "practice":
        result = None if row["minutes"] is None else {
            "minutes": row["minutes"], "feedback": row["feedback"],
            "nextStep": row["next_step"], "practicedOn": row["practiced_on"],
        }
        action.update(
            skillId=row["skill_id"], difficulty=row["difficulty"], method=row["method"], result=result,
            scheduled=bool(row["is_scheduled"]),
        )
    return action


def list_actions(database_path: Path, scheduled_date: str) -> list[dict]:
    with closing(connect(database_path)) as connection:
        return read_actions(connection, "a.scheduled_date = ? AND a.is_scheduled = 1", (scheduled_date,))


def read_actions(connection: sqlite3.Connection, condition: str, parameters: tuple = ()) -> list[dict]:
    rows = connection.execute(
        f"{ACTION_SELECT} WHERE {condition} ORDER BY a.scheduled_date, a.id", parameters
    )
    return [serialize_action(row) for row in rows]


def find_action(connection: sqlite3.Connection, action_id: int) -> Optional[dict]:
    row = connection.execute(f"{ACTION_SELECT} WHERE a.id = ?", (action_id,)).fetchone()
    return serialize_action(row) if row else None


def get_action(database_path: Path, action_id: int) -> Optional[dict]:
    with closing(connect(database_path)) as connection:
        return find_action(connection, action_id)


def require_reference(
    connection: sqlite3.Connection, table: str, record_id: Optional[int], message: str
) -> Optional[sqlite3.Row]:
    if record_id is None:
        return None
    row = connection.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone()
    if row is None:
        raise RecordValidationError(message)
    return row


def validate_action_references(connection: sqlite3.Connection, fields: dict):
    require_reference(connection, "month_goals", fields.get("monthGoalId"), "找不到关联的月目标。")
    require_reference(connection, "skills", fields.get("skillId"), "找不到选择的技能。")


def save_practice_result(connection: sqlite3.Connection, action_id: int, result: dict):
    connection.execute(
        """
        INSERT INTO practice_results (action_id, minutes, feedback, next_step, practiced_on)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(action_id) DO UPDATE SET
            minutes = excluded.minutes, feedback = excluded.feedback,
            next_step = excluded.next_step, practiced_on = excluded.practiced_on
        """,
        (action_id, result["minutes"], result["feedback"], result["nextStep"], result["practicedOn"]),
    )


def add_action(
    database_path: Path, title: str, scheduled_date: str, *,
    kind: str = "temporary", month_goal_id: Optional[int] = None, skill_id: Optional[int] = None,
    difficulty: str = "", method: str = "", result: Optional[dict] = None,
    resource_id: Optional[int] = None, hobby_id: Optional[int] = None,
) -> dict:
    with closing(connect(database_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        validate_action_references(connection, {"monthGoalId": month_goal_id, "skillId": skill_id})
        require_reference(connection, "learning_resources", resource_id, "找不到关联的学习资料。")
        require_reference(connection, "hobbies", hobby_id, "找不到关联的爱好。")
        cursor = connection.execute(
            """
            INSERT INTO actions (
                title, scheduled_date, kind, month_goal_id, skill_id, difficulty, method, completed, is_scheduled,
                learning_resource_id, hobby_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title, scheduled_date, kind, month_goal_id, skill_id,
                difficulty, method, result is not None, result is None, resource_id, hobby_id,
            ),
        )
        action_id = cursor.lastrowid
        if result is not None:
            save_practice_result(connection, action_id, result)
        return find_action(connection, action_id)


def update_action(
    database_path: Path,
    action_id: int,
    changes: dict,
) -> Optional[dict]:
    with closing(connect(database_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        action = find_action(connection, action_id)
        if action is None:
            return None

        fields = changes.copy()
        result = fields.pop("result", None)
        allowed = {"title", "date", "completed"}
        if action.get("kind") in ("plan", "practice"):
            allowed.add("monthGoalId")
        if action.get("kind") == "contact":
            allowed.discard("title")
        if action.get("kind") == "contact" and fields.get("completed") is False and action["completed"]:
            pending = connection.execute(
                "SELECT 1 FROM actions WHERE contact_id = ? AND completed = 0", (action["contactId"],),
            ).fetchone()
            joined = connection.execute(
                "SELECT 1 FROM career_communications WHERE action_id = ?", (action_id,),
            ).fetchone()
            if pending or joined:
                raise RecordValidationError("该跟进已有沟通记录或后续安排，请到联系人页面查看。")
        if action.get("kind") == "practice":
            allowed.update(("skillId", "difficulty", "method"))
            recorded = result is not None or action["result"] is not None
            if "completed" in fields and fields["completed"] != recorded:
                raise RecordValidationError("请填写或更正练习结果。")
            if result is not None:
                fields["completed"] = True
        elif result is not None:
            raise RecordValidationError("该事项无法保存练习结果。")
        if fields.keys() - allowed:
            raise RecordValidationError("该事项不支持这些更正。")
        validate_action_references(connection, fields)

        assignments = ", ".join(f"{ACTION_COLUMNS[field]} = ?" for field in fields)
        connection.execute(f"UPDATE actions SET {assignments} WHERE id = ?", (*fields.values(), action_id))
        if result is not None:
            save_practice_result(connection, action_id, result)
        return find_action(connection, action_id)
