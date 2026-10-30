"""Parcours d'apprentissage : chargement des leçons et déblocage.

Les contenus sont des fichiers JSON indépendants du code, ce qui permet de
les traduire ou de les enrichir sans toucher au moteur.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import config
from db.repository import Database


def _lesson_files() -> list[Path]:
    return sorted(config.LESSONS_DIR.glob("*.json"))


def load_lessons() -> list[dict[str, Any]]:
    """Charge toutes les leçons, triées par ordre pédagogique."""
    lessons: list[dict[str, Any]] = []
    for path in _lesson_files():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        data.setdefault("id", path.stem)
        data.setdefault("order", len(lessons) + 1)
        data["_file"] = path.name
        lessons.append(data)
    lessons.sort(key=lambda lesson: int(lesson.get("order", 0)))
    return lessons


def get_lesson(lesson_id: str) -> dict[str, Any] | None:
    for lesson in load_lessons():
        if lesson["id"] == lesson_id:
            return lesson
    return None


def sync_progress(database: Database) -> dict[str, dict[str, Any]]:
    """Initialise la progression : leçon 1 disponible, suivantes verrouillées."""
    lessons = load_lessons()
    progress = database.get_progress()
    for index, lesson in enumerate(lessons):
        lesson_id = lesson["id"]
        if lesson_id in progress:
            continue
        status = "available" if index == 0 else "locked"
        database.set_progress(lesson_id, status)
    return database.get_progress()


def lessons_with_progress(database: Database) -> list[dict[str, Any]]:
    """Renvoie les leçons enrichies de leur statut et du statut précédent."""
    lessons = load_lessons()
    progress = database.get_progress()
    if not progress and lessons:
        progress = sync_progress(database)
    enriched: list[dict[str, Any]] = []
    previous_completed = True
    for lesson in lessons:
        lesson_id = lesson["id"]
        entry = progress.get(lesson_id, {})
        status = entry.get("status", "locked")
        if previous_completed and status == "locked":
            status = "available"
        if status not in ("locked", "available", "completed"):
            status = "locked"
        lesson_data = dict(lesson)
        lesson_data.pop("_file", None)
        lesson_data["status"] = status
        lesson_data["attempts"] = int(entry.get("attempts", 0))
        lesson_data["unlocked"] = status != "locked"
        enriched.append(lesson_data)
        previous_completed = status == "completed"
    return enriched


def complete_lesson(lesson_id: str, database: Database) -> dict[str, Any]:
    """Marque une leçon terminée et débloque la suivante."""
    lessons = load_lessons()
    lesson = next((item for item in lessons if item["id"] == lesson_id), None)
    if lesson is None:
        return {"ok": False, "error": "Leçon introuvable."}
    database.set_progress(lesson_id, "completed", increment_attempts=True)
    index = lessons.index(lesson)
    if index + 1 < len(lessons):
        next_id = lessons[index + 1]["id"]
        current = database.get_progress().get(next_id, {})
        if current.get("status", "locked") == "locked":
            database.set_progress(next_id, "available")
    return {"ok": True, "lesson": lesson_id, "next": lessons[index + 1]["id"] if index + 1 < len(lessons) else None}


def grade_lesson(lesson_id: str, answers: list[int]) -> dict[str, Any]:
    """Corrige les réponses d'un quiz et indique les erreurs."""
    lesson = get_lesson(lesson_id)
    if lesson is None:
        return {"ok": False, "error": "Leçon introuvable."}
    quiz = lesson.get("quiz", [])
    results: list[dict[str, Any]] = []
    correct = 0
    for index, question in enumerate(quiz):
        expected = int(question.get("answer", 0))
        given = int(answers[index]) if index < len(answers) else -1
        is_correct = given == expected
        correct += 1 if is_correct else 0
        results.append(
            {
                "question": index,
                "correct": is_correct,
                "expected": expected,
                "given": given,
                "explanation": question.get("explanation", ""),
            }
        )
    return {
        "ok": True,
        "lesson": lesson_id,
        "correct": correct,
        "total": len(quiz),
        "passed": correct == len(quiz),
        "results": results,
    }


__all__ = [
    "complete_lesson",
    "get_lesson",
    "grade_lesson",
    "lessons_with_progress",
    "load_lessons",
    "sync_progress",
]
