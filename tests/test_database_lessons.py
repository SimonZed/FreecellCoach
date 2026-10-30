"""Tests de la base, des leçons et de la progression."""

from __future__ import annotations

from pathlib import Path

from coach.lessons import complete_lesson, grade_lesson, lessons_with_progress, sync_progress
from db.repository import Database


def test_progress_unlocks_lessons(tmp_path: Path) -> None:
    database = Database(tmp_path / "lessons.db")
    database.init_schema()
    progress = sync_progress(database)
    lessons = lessons_with_progress(database)
    assert len(lessons) == 9
    assert lessons[0]["status"] == "available"
    assert lessons[1]["status"] == "locked"

    result = grade_lesson("01-regles", [0, 2])
    assert result["passed"]
    complete_lesson("01-regles", database)
    lessons = lessons_with_progress(database)
    assert lessons[0]["status"] == "completed"
    assert lessons[1]["status"] == "available"


def test_lesson_grade_failure() -> None:
    result = grade_lesson("02-fondations", [0, 0])
    assert not result["passed"]
    assert result["correct"] == 1


def test_database_stats_and_settings(tmp_path: Path) -> None:
    database = Database(tmp_path / "stats.db")
    database.init_schema()
    assert database.get_setting("missing", "default") == "default"
    database.set_setting("preferences", {"theme": "dark"})
    assert database.get_setting("preferences") == {"theme": "dark"}
    stats = database.stats()
    assert stats["games"] == 0
    assert stats["win_rate"] == 0
    assert stats["suggested_level"] == 1
