"""ZIP export and import of the local learning database.

Both directions use SQLite's online backup API instead of copying files. That
gives consistent snapshots while the app is running, and an import replaces the
content in one transaction without swapping a file that Windows keeps locked.
"""
import json
import logging
import shutil
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import BinaryIO, Callable
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

logger = logging.getLogger(__name__)

DB_MEMBER = "data/database/language_coach.db"
INFO_MEMBER = "backup-info.json"
FORMAT_VERSION = 1
MAX_DATABASE_BYTES = 1024 * 1024 * 1024
REQUIRED_COLUMNS = {
    "conversations": {"id", "title", "created_at", "updated_at"},
    "messages": {"id", "conversation_id", "role", "content", "created_at"},
}


class BackupError(ValueError):
    """The uploaded file is not a usable backup. The message is shown to the user."""


def create_backup(db_path: Path, target_dir: Path, prefix: str) -> Path:
    """Write a consistent snapshot of the database to a new ZIP in target_dir."""
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    archive_path = target_dir / f"{prefix}-{stamp}.zip"
    with TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "snapshot.db"
        _copy_database(db_path, snapshot)
        try:
            with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
                archive.write(snapshot, DB_MEMBER)
                archive.writestr(INFO_MEMBER, json.dumps(
                    {"format_version": FORMAT_VERSION, "application": "Language Coach"}))
        except BaseException:
            archive_path.unlink(missing_ok=True)
            raise
    logger.info("Backup created: %s", archive_path)
    return archive_path


def restore_backup(upload: BinaryIO, db_path: Path, safety_dir: Path,
                   prepare: Callable[[Path], None]) -> Path:
    """Validate an uploaded ZIP and replace the database content with it.

    prepare brings the uploaded database to the current schema before any existing data is touched.
    Returns the path of the safety backup taken from the previous data.
    """
    with TemporaryDirectory() as tmp:
        candidate = Path(tmp) / "candidate.db"
        _extract_database(upload, candidate)
        _validate_database(candidate)
        prepare(candidate)
        safety_backup = create_backup(db_path, safety_dir, "before-import")
        _copy_database(candidate, db_path)
    logger.info("Backup imported; previous data saved to %s", safety_backup)
    return safety_backup


def _copy_database(source: Path, target: Path) -> None:
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)


def _extract_database(upload: BinaryIO, target: Path) -> None:
    try:
        with ZipFile(upload) as archive:
            names = [info.filename for info in archive.infolist()]
            if any(_is_unsafe(name) for name in names):
                raise BackupError("The ZIP contains unsafe file paths.")
            if names.count(DB_MEMBER) != 1:
                raise BackupError("The ZIP does not contain a Language Coach database.")
            _check_format(archive, names)
            if archive.getinfo(DB_MEMBER).file_size > MAX_DATABASE_BYTES:
                raise BackupError("The database in the ZIP is too large.")
            # Only this one member is read, and always to a path we chose.
            # zipfile never yields more bytes than the declared size and checks the CRC.
            with archive.open(DB_MEMBER) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    except BackupError:
        raise
    except (BadZipFile, EOFError, NotImplementedError, RuntimeError, ValueError) as exc:
        raise BackupError("The file is not a valid ZIP archive.") from exc
    except Exception as exc:
        # Decompressors raise their own types (e.g. zlib.error) for damaged data.
        if isinstance(exc, OSError):
            raise
        raise BackupError("The ZIP archive is damaged.") from exc


def _is_unsafe(name: str) -> bool:
    path = PurePosixPath(name.replace("\\", "/"))
    return path.is_absolute() or ".." in path.parts or ":" in name


def _check_format(archive: ZipFile, names: list[str]) -> None:
    if INFO_MEMBER not in names:
        return
    if archive.getinfo(INFO_MEMBER).file_size > 64 * 1024:
        raise BackupError("The backup information in the ZIP is invalid.")
    try:
        version = json.loads(archive.read(INFO_MEMBER))["format_version"]
    except (ValueError, KeyError, TypeError) as exc:
        raise BackupError("The backup information in the ZIP is invalid.") from exc
    if version != FORMAT_VERSION:
        raise BackupError(f"Backup format {version} is not supported by this version.")


def _validate_database(path: Path) -> None:
    try:
        with closing(sqlite3.connect(path)) as con:
            con.execute("PRAGMA trusted_schema=OFF")
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("The database in the ZIP is damaged.")
            objects = con.execute("SELECT type, name FROM sqlite_master").fetchall()
            if any(kind in ("trigger", "view") for kind, _ in objects):
                raise BackupError("The database in the ZIP contains unexpected content.")
            for table, required in REQUIRED_COLUMNS.items():
                columns = {row[1] for row in con.execute(f"PRAGMA table_info({table})")}
                if not required <= columns:
                    raise BackupError("The ZIP does not contain a Language Coach database.")
            if con.execute("PRAGMA foreign_key_check").fetchone():
                raise BackupError("The database in the ZIP contains inconsistent data.")
    except sqlite3.DatabaseError as exc:
        raise BackupError("The database in the ZIP is damaged.") from exc
