"""Brings a database file to the current schema with Alembic."""
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect
from sqlalchemy.pool import NullPool

from . import models  # noqa: F401  (registers all tables)
from .backup import BackupError, create_backup
from .database import Base

logger = logging.getLogger(__name__)
MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def upgrade_database(db_path: Path, backup_dir: Path | None = None) -> None:
    """Apply missing migrations. With backup_dir, existing data is saved there first."""
    config = Config()
    config.set_main_option("script_location", MIGRATIONS_DIR.as_posix().replace("%", "%%"))
    head = ScriptDirectory.from_config(config).get_current_head()
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", poolclass=NullPool)
    try:
        with engine.connect() as connection:
            current = MigrationContext.configure(connection).get_current_revision()
            has_data = bool(inspect(connection).get_table_names())
        if current == head:
            return
        if has_data and backup_dir:
            create_backup(db_path, backup_dir, "before-update")
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        logger.info("Database updated from %s to %s", current, head)
    finally:
        engine.dispose()


def prepare_import(db_path: Path) -> None:
    """Upgrade an uploaded database and check that every expected table and column exists."""
    try:
        upgrade_database(db_path)
        engine = create_engine(f"sqlite:///{db_path.as_posix()}", poolclass=NullPool)
        try:
            inspector = inspect(engine)
            complete = all(
                inspector.has_table(table.name)
                and {column.name for column in table.columns} <= {c["name"] for c in inspector.get_columns(table.name)}
                for table in Base.metadata.sorted_tables)
        finally:
            engine.dispose()
    except Exception as exc:
        logger.warning("Uploaded database could not be upgraded", exc_info=True)
        raise BackupError("The backup does not fit this version of Language Coach. "
                          "It may come from a newer version.") from exc
    if not complete:
        raise BackupError("The database in the ZIP is incomplete.")
