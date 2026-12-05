"""SQLite migrator versioned by ``PRAGMA user_version``.

The baseline schema (``db/schema.sql``) is version 1. Later migrations live
in ``db/migrations/`` and are named ``002_description.sql``,
``003_description.sql``, etc.

Each file is applied in its own transaction, with ``PRAGMA user_version``
updated in the same transaction. A consistent database backup is taken before
starting a series of migrations.
"""

from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

BASELINE_VERSION = 1
MIGRATIONS_DIR = Path(__file__).with_name("migrations")
SCHEMA_PATH = Path(__file__).with_name("schema.sql")
_MIGRATION_RE = re.compile(r"^(?P<version>\d{3})_(?P<label>.+)\.sql$")
_BACKUP_KEEP = 3


class MigrationError(RuntimeError):
    """Migration error (invalid file, failing SQL, etc.)."""


class DatabaseTooNewError(MigrationError):
    """The database was created by a newer version of the application."""

    def __init__(self, current: int, supported: int) -> None:
        self.current = current
        self.supported = supported
        super().__init__(
            "The FreeCell Coach database was created by a newer version of the "
            f"application (schema {current}, supported version "
            f"{supported}). No write was performed. Install the latest "
            "version of FreeCell Coach or restore a backup."
        )


@dataclass(frozen=True)
class Migration:
    version: int
    path: Path


@dataclass(frozen=True)
class MigrationResult:
    from_version: int
    to_version: int
    applied: tuple[int, ...] = ()
    backup: Path | None = None


def discover_migrations(migrations_dir: Path | str | None = None) -> list[Migration]:
    """List valid SQL migrations, sorted by ascending version."""
    directory = Path(migrations_dir) if migrations_dir is not None else Path(MIGRATIONS_DIR)
    if not directory.is_dir():
        return []
    found: dict[int, Path] = {}
    for path in sorted(directory.glob("*.sql")):
        match = _MIGRATION_RE.match(path.name)
        if not match:
            continue
        version = int(match.group("version"))
        if version < 2:
            raise MigrationError(
                f"Migration {path.name} must start at version 002 "
                "(the baseline schema is already version 1)."
            )
        if version in found:
            raise MigrationError(
                f"Two migrations use version {version}: "
                f"{found[version].name} and {path.name}."
            )
        found[version] = path
    return [Migration(version=version, path=found[version]) for version in sorted(found)]


def known_version(migrations_dir: Path | str | None = None) -> int:
    """Schema version known by this application."""
    migrations = discover_migrations(migrations_dir)
    return max((BASELINE_VERSION, *(migration.version for migration in migrations)))


def read_user_version(connection: sqlite3.Connection) -> int:
    row = connection.execute("PRAGMA user_version").fetchone()
    return int(row[0]) if row else 0


def default_backup_dir(db_path: Path | str) -> Path:
    """Backup directory requested by the desktop application.

    On Windows, backups go to ``%APPDATA%\\FreeCellCoach``. Elsewhere (or if
    ``APPDATA`` is missing), back up next to the database.
    """
    path = Path(db_path)
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata).expanduser().resolve() / "FreeCellCoach"
    return path.parent


def backup_database(
    db_path: Path | str,
    backup_dir: Path | str | None = None,
    *,
    timestamp: str | None = None,
    keep: int = _BACKUP_KEEP,
) -> Path | None:
    """Consistent backup of ``db_path`` before migration.

    Uses the SQLite backup API to include WAL contents. Returns the created
    path, or ``None`` if the database does not exist / is empty.
    """
    path = Path(db_path)
    if not path.exists() or path.stat().st_size == 0:
        return None
    directory = Path(backup_dir) if backup_dir is not None else default_backup_dir(path)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = timestamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    target = directory / f"{path.name}.bak-{stamp}"
    temporary = directory / f"{target.name}.tmp"

    source = sqlite3.connect(path)
    destination = sqlite3.connect(temporary)
    try:
        source.backup(destination)
        destination.commit()
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    finally:
        destination.close()
        source.close()
    os.replace(temporary, target)
    _prune_backups(directory, path.name, keep)
    return target


def _prune_backups(directory: Path, db_name: str, keep: int) -> None:
    if keep < 0:
        return
    backups = sorted(
        path
        for path in directory.glob(f"{db_name}.bak-*")
        if path.is_file() and not path.name.endswith(".tmp")
    )
    for old in backups[: max(0, len(backups) - keep)]:
        old.unlink(missing_ok=True)


def _apply_script(connection: sqlite3.Connection, sql: str, version: int) -> None:
    """Run a SQL script and set ``user_version`` in the same transaction."""
    wrapped = f"BEGIN IMMEDIATE;\n{sql}\nPRAGMA user_version = {int(version)};\nCOMMIT;"
    try:
        connection.executescript(wrapped)
    except Exception:
        # ``executescript`` leaves the transaction open after an error.
        try:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise


def migrate(
    db_path: Path | str,
    *,
    backup_dir: Path | str | None = None,
    migrations_dir: Path | str | None = None,
    schema_path: Path | str | None = None,
    backup_timestamp: str | None = None,
) -> MigrationResult:
    """Apply missing migrations to the database.

    - first check that the database is not newer than the application;
    - back up the existing database before any migration;
    - apply the baseline schema then each file in its own transaction.
    """
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists() and path.stat().st_size > 0
    migrations = discover_migrations(migrations_dir)
    target_version = max((BASELINE_VERSION, *(m.version for m in migrations)))
    schema = Path(schema_path) if schema_path is not None else SCHEMA_PATH

    connection = sqlite3.connect(path, timeout=10, isolation_level=None)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        current_version = read_user_version(connection)
        start_version = current_version
        if current_version > target_version:
            raise DatabaseTooNewError(current_version, target_version)
        if current_version == target_version:
            return MigrationResult(
                from_version=current_version,
                to_version=current_version,
            )

        backup = None
        if existed:
            backup = backup_database(
                path,
                backup_dir,
                timestamp=backup_timestamp,
            )
            if backup is None:
                raise MigrationError(
                    "Could not back up the database before migration; "
                    "no migration was applied."
                )

        applied: list[int] = []
        if current_version < BASELINE_VERSION:
            try:
                _apply_script(
                    connection,
                    schema.read_text(encoding="utf-8"),
                    BASELINE_VERSION,
                )
            except Exception as exc:
                raise MigrationError(
                    f"Baseline schema failed ({schema.name}): {exc}"
                ) from exc
            current_version = BASELINE_VERSION
            applied.append(BASELINE_VERSION)

        for migration in migrations:
            if migration.version <= current_version:
                continue
            try:
                _apply_script(
                    connection,
                    migration.path.read_text(encoding="utf-8"),
                    migration.version,
                )
            except Exception as exc:
                raise MigrationError(
                    f"Migration {migration.path.name} failed: {exc}"
                ) from exc
            current_version = migration.version
            applied.append(migration.version)

        return MigrationResult(
            from_version=start_version,
            to_version=current_version,
            applied=tuple(applied),
            backup=backup,
        )
    finally:
        connection.close()


__all__ = [
    "BASELINE_VERSION",
    "DatabaseTooNewError",
    "Migration",
    "MigrationError",
    "MigrationResult",
    "backup_database",
    "default_backup_dir",
    "discover_migrations",
    "known_version",
    "migrate",
    "read_user_version",
]
