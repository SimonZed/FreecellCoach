"""Tests du versionnement SQLite, des sauvegardes et de la fusion seed."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from db.migrator import (
    DatabaseTooNewError,
    MigrationError,
    backup_database,
    default_backup_dir,
    migrate,
    read_user_version,
)
from db.repository import Database

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "db" / "schema.sql"


def _create_v1(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.executescript(SCHEMA.read_text(encoding="utf-8"))
    finally:
        connection.close()
    with sqlite3.connect(path) as check:
        assert read_user_version(check) == 1


def _write_migration(directory: Path, name: str, sql: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(sql, encoding="utf-8")
    return path


def _insert_deal(
    connection: sqlite3.Connection,
    key: str,
    *,
    initial_state: str,
    number: int | None = None,
    seed: str | None = None,
) -> int:
    cursor = connection.execute(
        "INSERT INTO deals (deal_key, source, number, seed, level, initial_state, in_pool) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            key,
            "ms" if number is not None else "random",
            number,
            seed,
            2,
            initial_state,
            1,
        ),
    )
    return int(cursor.lastrowid)


def test_fresh_database_gets_version_1(tmp_path) -> None:
    database = Database(tmp_path / "fresh.db", backup_dir=tmp_path / "backups")
    database.init_schema()
    with database.connect() as connection:
        assert read_user_version(connection) == 1
    assert not (tmp_path / "backups").exists()


def test_unversioned_existing_database_gets_baseline_and_backup(tmp_path) -> None:
    db_path = tmp_path / "legacy.db"
    _create_v1(db_path)
    with sqlite3.connect(db_path) as connection:
        connection.execute("PRAGMA user_version = 0")
        connection.commit()

    result = migrate(
        db_path,
        backup_dir=tmp_path / "backups",
        migrations_dir=tmp_path / "empty-migrations",
        backup_timestamp="20260102-030404",
    )

    assert result.from_version == 0
    assert result.to_version == 1
    assert result.applied == (1,)
    assert result.backup is not None
    with sqlite3.connect(db_path) as connection:
        assert read_user_version(connection) == 1
    with sqlite3.connect(result.backup) as backup:
        assert read_user_version(backup) == 0


def test_v1_applies_next_migration_in_transaction(tmp_path) -> None:
    db_path = tmp_path / "v1.db"
    _create_v1(db_path)
    migrations = tmp_path / "migrations"
    _write_migration(
        migrations,
        "002_add_widgets.sql",
        "CREATE TABLE widgets (id INTEGER PRIMARY KEY, name TEXT NOT NULL);\n"
        "INSERT INTO widgets (name) VALUES ('rouage');\n",
    )
    backups = tmp_path / "backups"

    result = migrate(
        db_path,
        backup_dir=backups,
        migrations_dir=migrations,
        backup_timestamp="20260102-030405",
    )

    assert result.from_version == 1
    assert result.to_version == 2
    assert result.applied == (2,)
    assert result.backup == backups / f"{db_path.name}.bak-20260102-030405"
    with sqlite3.connect(db_path) as connection:
        assert read_user_version(connection) == 2
        assert connection.execute("SELECT name FROM widgets").fetchone() == ("rouage",)
    with sqlite3.connect(result.backup) as backup:
        assert read_user_version(backup) == 1
        assert backup.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='widgets'"
        ).fetchone() is None


def test_failed_migration_rolls_back_and_keeps_backup(tmp_path) -> None:
    db_path = tmp_path / "broken.db"
    _create_v1(db_path)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "INSERT INTO settings (key, value) VALUES ('sentinel', '\"intact\"')"
        )
        connection.commit()

    migrations = tmp_path / "migrations"
    _write_migration(
        migrations,
        "002_broken.sql",
        "CREATE TABLE broken_temp (id INTEGER);\n"
        "INSERT INTO broken_temp (id) VALUES (1);\n"
        "SELECT * FROM table_qui_n_existe_pas;\n",
    )
    backups = tmp_path / "backups"

    with pytest.raises(MigrationError, match="002_broken.sql"):
        migrate(
            db_path,
            backup_dir=backups,
            migrations_dir=migrations,
            backup_timestamp="20260102-030406",
        )

    with sqlite3.connect(db_path) as connection:
        assert read_user_version(connection) == 1
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='broken_temp'"
        ).fetchone() is None
        assert connection.execute(
            "SELECT value FROM settings WHERE key='sentinel'"
        ).fetchone() == ('"intact"',)

    backup = backups / f"{db_path.name}.bak-20260102-030406"
    assert backup.is_file()
    with sqlite3.connect(backup) as connection:
        assert read_user_version(connection) == 1
        assert connection.execute(
            "SELECT value FROM settings WHERE key='sentinel'"
        ).fetchone() == ('"intact"',)


def test_newer_database_is_refused_without_writing(tmp_path) -> None:
    db_path = tmp_path / "future.db"
    _create_v1(db_path)
    with sqlite3.connect(db_path) as connection:
        connection.execute("PRAGMA user_version = 99")
        connection.commit()
        before = db_path.read_bytes()

    backups = tmp_path / "backups"
    migrations = tmp_path / "migrations"
    _write_migration(migrations, "002_never.sql", "CREATE TABLE never (id INTEGER);")

    with pytest.raises(DatabaseTooNewError) as error:
        migrate(db_path, backup_dir=backups, migrations_dir=migrations)

    assert error.value.current == 99
    assert error.value.supported == 2
    assert "plus récente" in str(error.value)
    assert "Aucune écriture" in str(error.value)
    assert db_path.read_bytes() == before
    assert not backups.exists()
    with sqlite3.connect(db_path) as connection:
        assert read_user_version(connection) == 99
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='never'"
        ).fetchone() is None


def test_backups_are_pruned_to_three(tmp_path) -> None:
    db_path = tmp_path / "freecell.db"
    _create_v1(db_path)
    backups = tmp_path / "backups"
    for stamp in (
        "20260101-000001",
        "20260101-000002",
        "20260101-000003",
        "20260101-000004",
    ):
        assert backup_database(db_path, backups, timestamp=stamp) is not None
    names = sorted(path.name for path in backups.iterdir())
    assert names == [
        "freecell.db.bak-20260101-000002",
        "freecell.db.bak-20260101-000003",
        "freecell.db.bak-20260101-000004",
    ]


@pytest.mark.skipif(os.name != "nt", reason="%APPDATA% spécifique à Windows")
def test_default_backup_dir_uses_appdata(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert default_backup_dir(tmp_path / "freecell.db") == tmp_path / "FreeCellCoach"


def test_seed_merge_inserts_missing_deals_only(tmp_path) -> None:
    seed_path = tmp_path / "seed.db"
    _create_v1(seed_path)
    with sqlite3.connect(seed_path) as seed:
        _insert_deal(seed, "ms:1", number=1, initial_state="seed-state-1")
        _insert_deal(seed, "ms:2", number=2, initial_state="seed-state-2")
        seed.commit()

    target_path = tmp_path / "user.db"
    _create_v1(target_path)
    with sqlite3.connect(target_path) as target:
        deal_id = _insert_deal(target, "ms:1", number=1, initial_state="user-state-1")
        target.execute(
            "INSERT INTO games (deal_id, started_at, result, moves_count, time_seconds) "
            "VALUES (?, '2026-01-01T00:00:00+00:00', 'won', 5, 12.5)",
            (deal_id,),
        )
        target.execute(
            "INSERT INTO settings (key, value) VALUES ('preferences', '{\"theme\": \"dark\"}')"
        )
        target.execute(
            "INSERT INTO progress (lesson_id, status, attempts) VALUES ('lesson-1', 'completed', 3)"
        )
        target.commit()

    database = Database(target_path, backup_dir=tmp_path / "backups")
    assert database.merge_seed(seed_path) == 1
    assert database.merge_seed(seed_path) == 0

    with database.connect() as connection:
        assert connection.execute(
            "SELECT initial_state FROM deals WHERE deal_key='ms:1'"
        ).fetchone()["initial_state"] == "user-state-1"
        assert connection.execute(
            "SELECT initial_state FROM deals WHERE deal_key='ms:2'"
        ).fetchone()["initial_state"] == "seed-state-2"
        assert connection.execute("SELECT COUNT(*) AS n FROM deals").fetchone()["n"] == 2
        assert connection.execute("SELECT COUNT(*) AS n FROM games").fetchone()["n"] == 1
        assert connection.execute(
            "SELECT result, moves_count, time_seconds FROM games"
        ).fetchone()["result"] == "won"
        assert connection.execute(
            "SELECT value FROM settings WHERE key='preferences'"
        ).fetchone()["value"] == '{"theme": "dark"}'
        assert connection.execute(
            "SELECT status, attempts FROM progress WHERE lesson_id='lesson-1'"
        ).fetchone()["status"] == "completed"
