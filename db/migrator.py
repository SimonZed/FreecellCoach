"""Migrateur SQLite versionné par ``PRAGMA user_version``.

Le schéma de base (``db/schema.sql``) correspond à la version 1. Les
migrations suivantes vivent dans ``db/migrations/`` et sont nommées
``002_description.sql``, ``003_description.sql``, etc.

Chaque fichier est appliqué dans sa propre transaction, avec la mise à jour
de ``PRAGMA user_version`` dans la même transaction. Une sauvegarde cohérente
de la base est faite avant de commencer une série de migrations.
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
    """Erreur de migration (fichier invalide, SQL en échec, etc.)."""


class DatabaseTooNewError(MigrationError):
    """La base a été créée par une version plus récente de l'application."""

    def __init__(self, current: int, supported: int) -> None:
        self.current = current
        self.supported = supported
        super().__init__(
            "La base de données FreeCell Coach a été créée par une version plus "
            f"récente de l'application (schéma {current}, version prise en charge "
            f"{supported}). Aucune écriture n'a été effectuée. Installez la "
            "dernière version de FreeCell Coach ou restaurez une sauvegarde."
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
    """Liste les migrations SQL valides, triées par version croissante."""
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
                f"La migration {path.name} doit commencer à la version 002 "
                "(le schéma de base est déjà la version 1)."
            )
        if version in found:
            raise MigrationError(
                f"Deux migrations utilisent la version {version} : "
                f"{found[version].name} et {path.name}."
            )
        found[version] = path
    return [Migration(version=version, path=found[version]) for version in sorted(found)]


def known_version(migrations_dir: Path | str | None = None) -> int:
    """Version de schéma connue par cette application."""
    migrations = discover_migrations(migrations_dir)
    return max((BASELINE_VERSION, *(migration.version for migration in migrations)))


def read_user_version(connection: sqlite3.Connection) -> int:
    row = connection.execute("PRAGMA user_version").fetchone()
    return int(row[0]) if row else 0


def default_backup_dir(db_path: Path | str) -> Path:
    """Dossier de sauvegarde demandé par l'application de bureau.

    Sur Windows, les sauvegardes vont dans ``%APPDATA%\\FreeCellCoach``.
    Ailleurs (ou si ``APPDATA`` manque), on sauvegarde à côté de la base.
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
    """Sauvegarde cohérente de ``db_path`` avant migration.

    Utilise l'API de sauvegarde SQLite pour inclure le contenu du WAL. Retourne
    le chemin créé, ou ``None`` si la base n'existe pas / est vide.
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
    """Exécute un script SQL et fixe ``user_version`` dans la même transaction."""
    wrapped = f"BEGIN IMMEDIATE;\n{sql}\nPRAGMA user_version = {int(version)};\nCOMMIT;"
    try:
        connection.executescript(wrapped)
    except Exception:
        # ``executescript`` laisse la transaction ouverte après une erreur.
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
    """Applique les migrations manquantes à la base.

    - vérifie d'abord que la base n'est pas plus récente que l'application ;
    - sauvegarde la base existante avant toute migration ;
    - applique le schéma baseline puis chaque fichier dans sa transaction.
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
                    "Impossible de sauvegarder la base avant migration ; "
                    "aucune migration n'a été appliquée."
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
                    f"Échec du schéma de base ({schema.name}) : {exc}"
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
                    f"Échec de la migration {migration.path.name} : {exc}"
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
