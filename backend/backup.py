from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import zipfile
import zlib

from .api_validation import ApiError
from .database import MIGRATIONS, connect, migrate
from .library import MAX_IMAGE_BYTES, image_type
from .pages import check_stored_pages
from .settings import validate_setting


FORMAT_VERSION = 1
MAX_BACKUP_SIZE = 512 * 1024 * 1024
MAX_ARCHIVE_SIZE = MAX_BACKUP_SIZE + 1024 * 1024
MANIFEST = "manifest.json"
DATABASE = "lifeos.sqlite3"


class BackupError(ValueError):
    pass


def export_backup(database_path: Path, archive_path: Path):
    snapshot_path = archive_path.with_name(DATABASE)
    with closing(connect(database_path)) as source, closing(sqlite3.connect(snapshot_path)) as snapshot:
        source.backup(snapshot)
        version = snapshot.execute("PRAGMA user_version").fetchone()[0]
    if snapshot_path.stat().st_size > MAX_BACKUP_SIZE:
        raise BackupError("资料超过当前备份支持的 512 MB 上限。")
    metadata = {
        "application": "LifeOS",
        "formatVersion": FORMAT_VERSION,
        "databaseVersion": version,
        "exportedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "databaseSha256": file_digest(snapshot_path),
    }
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, json.dumps(metadata))
        archive.write(snapshot_path, DATABASE)


def file_digest(path: Path) -> str:
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def unpack_backup(archive_path: Path, database_path: Path, *, database_limit: int = MAX_BACKUP_SIZE) -> dict:
    with zipfile.ZipFile(archive_path) as archive:
        if sorted(archive.namelist()) != sorted([MANIFEST, DATABASE]):
            raise BackupError("备份文件内容不完整。")
        if archive.getinfo(MANIFEST).file_size > 4096 or archive.getinfo(DATABASE).file_size > database_limit:
            raise BackupError("备份文件过大。")
        metadata = json.loads(archive.read(MANIFEST))
        if not isinstance(metadata, dict) or metadata.get("application") != "LifeOS":
            raise BackupError("请选择 LifeOS 导出的备份文件。")
        if type(metadata.get("formatVersion")) is not int or metadata["formatVersion"] != FORMAT_VERSION:
            raise BackupError("此备份的文件格式版本暂不支持。")
        version = metadata.get("databaseVersion")
        if type(version) is not int or not 1 <= version <= len(MIGRATIONS):
            raise BackupError("此备份的数据库版本暂不支持。")
        try:
            export_time = datetime.fromisoformat(metadata["exportedAt"])
            if export_time.utcoffset() is None:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise BackupError("备份的导出时间无效。") from None
        with archive.open(DATABASE) as source, database_path.open("wb") as target:
            while chunk := source.read(1024 * 1024):
                target.write(chunk)
        if file_digest(database_path) != metadata.get("databaseSha256"):
            raise BackupError("备份内容的校验值不匹配。")
        return metadata


def schema(connection: sqlite3.Connection) -> list:
    return [tuple(row) for row in connection.execute("""
        SELECT type, name, tbl_name, sql FROM sqlite_schema
        WHERE name NOT LIKE 'sqlite\\_%' ESCAPE '\\'
        ORDER BY type, name
    """)]


def expected_schema(version: int) -> list:
    with closing(sqlite3.connect(":memory:")) as reference, reference:
        migrate(reference, version)
        return schema(reference)


def validate_database(connection: sqlite3.Connection, version: int):
    if connection.execute("PRAGMA user_version").fetchone()[0] != version or schema(connection) != expected_schema(version):
        raise BackupError("备份的数据库结构与版本不符。")
    checks = connection.execute("PRAGMA integrity_check").fetchall()
    if [row[0] for row in checks] != ["ok"] or connection.execute("PRAGMA foreign_key_check").fetchone():
        raise BackupError("备份中的数据或记录关联有损坏。")
    if version >= 2:
        kinds = ("temporary", "plan", "practice")
        if version >= 5:
            kinds += ("project", "contact")
        if version >= 7:
            kinds += ("learning", "hobby")
        allowed_kinds = ", ".join("?" for _ in kinds)
        invalid_relation = connection.execute(f"""
            SELECT 1 FROM month_goals AS month JOIN annual_goals AS annual ON month.annual_goal_id = annual.id
            WHERE substr(month.month, 1, 4) <> printf('%04d', annual.year)
            UNION ALL
            SELECT 1 FROM actions AS action LEFT JOIN practice_results AS result ON result.action_id = action.id
            WHERE action.kind NOT IN ({allowed_kinds})
                OR (action.kind NOT IN ('plan', 'practice') AND action.month_goal_id IS NOT NULL)
                OR (action.kind = 'practice' AND (action.skill_id IS NULL OR action.completed <> (result.action_id IS NOT NULL)))
                OR (action.kind <> 'practice' AND (action.skill_id IS NOT NULL OR result.action_id IS NOT NULL OR action.is_scheduled <> 1))
                OR (action.is_scheduled = 0 AND result.action_id IS NULL)
            LIMIT 1
        """, kinds).fetchone()
        if invalid_relation:
            raise BackupError("备份中的目标、行动或练习关联无效。")
    if version >= 3:
        validate_settings_and_attachments(connection)
    if version >= 5:
        invalid_career = connection.execute("""
            SELECT 1 FROM actions
            WHERE (kind = 'project') <> (project_id IS NOT NULL)
               OR (kind = 'contact') <> (contact_id IS NOT NULL)
            UNION ALL
            SELECT 1 FROM career_projects AS p JOIN actions AS a ON a.id = p.next_action_id
            WHERE a.project_id IS NOT p.id
            UNION ALL
            SELECT 1 FROM career_communications AS c JOIN actions AS a ON a.id = c.action_id
            WHERE a.contact_id IS NOT c.contact_id OR a.completed <> 1
            LIMIT 1
        """).fetchone()
        if invalid_career:
            raise BackupError("备份中的项目行动或联系人跟进关联无效。")
    if version >= 7:
        invalid_library = connection.execute("""
            SELECT 1 FROM actions
            WHERE (kind = 'learning') <> (learning_resource_id IS NOT NULL)
               OR (kind = 'hobby') <> (hobby_id IS NOT NULL)
            LIMIT 1
        """).fetchone()
        if invalid_library:
            raise BackupError("备份中的学习或爱好行动关联无效。")
        for content, media_type in connection.execute("""
            SELECT a.content, a.media_type FROM attachments AS a
            JOIN hobby_entries AS h ON h.attachment_id = a.id
        """):
            try:
                if len(content) > MAX_IMAGE_BYTES or image_type(content) != media_type:
                    raise BackupError("备份中的作品图片无效。")
            except ApiError:
                raise BackupError("备份中的作品图片无效。") from None
    if version >= 11:
        try:
            check_stored_pages(connection)
        except (ApiError, ValueError):
            raise BackupError("备份中的页面或页面图片无效。") from None


def validate_settings_and_attachments(connection: sqlite3.Connection):
    for key, value in connection.execute("SELECT key, value FROM settings"):
        try:
            validate_setting(key, json.loads(value))
        except (ApiError, ValueError):
            raise BackupError("备份中的设置无效。") from None
    for content, expected_digest in connection.execute("SELECT content, sha256 FROM attachments"):
        if hashlib.sha256(content).hexdigest() != expected_digest:
            raise BackupError("备份中有附件损坏。")


@contextmanager
def verified_backup(archive_path: Path, *, database_limit: int = MAX_BACKUP_SIZE):
    with TemporaryDirectory(prefix="lifeos-backup-check-") as directory:
        database_path = Path(directory) / DATABASE
        try:
            metadata = unpack_backup(archive_path, database_path, database_limit=database_limit)
            with closing(connect(database_path)) as source:
                source.execute("PRAGMA trusted_schema = OFF")
                validate_database(source, metadata["databaseVersion"])
                with source:
                    source.execute("BEGIN IMMEDIATE")
                    migrate(source)
                yield source, metadata
        except BackupError:
            raise
        except (zipfile.BadZipFile, zlib.error, RuntimeError, ValueError, TypeError, OverflowError) as error:
            raise BackupError("无法读取备份文件，文件可能有损坏。") from error
        except sqlite3.Error as error:
            raise BackupError("无法读取或恢复备份，原有资料已保留。") from error


def replace_records(target_path: Path, source: sqlite3.Connection):
    tables = [name for kind, name, _, _ in expected_schema(len(MIGRATIONS)) if kind == "table"]
    with closing(connect(target_path)) as target, target:
        target.execute("BEGIN IMMEDIATE")
        target.execute("PRAGMA defer_foreign_keys = ON")
        for table in tables:
            target.execute(f'DELETE FROM "{table}"')
        for table in tables:
            records = source.execute(f'SELECT * FROM "{table}"')
            placeholders = ", ".join("?" for _ in records.description)
            target.executemany(f'INSERT INTO "{table}" VALUES ({placeholders})', records)
        if target.execute("PRAGMA foreign_key_check").fetchone():
            raise BackupError("恢复后的记录关联无效，原有资料已保留。")


def reset_records(target_path: Path):
    with closing(sqlite3.connect(":memory:")) as empty, empty:
        migrate(empty)
        replace_records(target_path, empty)
