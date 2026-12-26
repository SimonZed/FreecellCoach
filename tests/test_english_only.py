"""Tests that everything the player can read is in English.

Two sources of French are covered: the files of the program, and the texts
that an older version, then in French, stored with its deals in the database.
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3

import pytest

import config
from app import create_app
from solver.difficulty import LEVEL_DESCRIPTIONS, LEVEL_NAMES

ROOT = config.BASE_DIR
FRENCH = re.compile(
    r"[éèêëàâçùûîïôœ«»]"
    r"|\b(?:donne|donnes|partie|carte|cartes|colonne|colonnes|réserve|coup|coups|niveau|"
    r"introuvable|avec|une|les|des|sont)\b",
    re.IGNORECASE,
)
FILES = sorted(
    path
    for pattern in (
        "*.py", "coach/*.py", "engine/*.py", "solver/*.py", "workers/*.py", "db/**/*.*",
        "lessons/*.json", "templates/*.html", "static/js/*.js", "static/css/*.css",
    )
    for path in ROOT.glob(pattern)
    if path.suffix in {".py", ".json", ".html", ".js", ".css", ".sql", ".md"}
)


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.relative_to(ROOT).as_posix())
def test_program_files_have_no_french(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if FRENCH.search(line)] == []


def test_deals_stored_in_french_are_shown_in_english(tmp_path):
    path = tmp_path / "user.db"
    shutil.copy2(config.SEED_DB_PATH, path)
    with sqlite3.connect(path) as connection:
        for deal_id, stats in connection.execute("SELECT id, solver_stats FROM deals").fetchall():
            data = json.loads(stats)
            data["difficulty"].update(
                label="Débutant",
                description="Donne très guidée : les cartes basses sont accessibles.",
                rationale=["Résoluble avec 1 cellule"],
            )
            connection.execute(
                "UPDATE deals SET solver_stats = ? WHERE id = ?",
                (json.dumps(data, ensure_ascii=False), deal_id),
            )
    connection.close()

    application = create_app(start_pool=False, db_path=path, seed_path=config.SEED_DB_PATH)
    application.testing = True
    client = application.test_client()
    try:
        for level in LEVEL_NAMES:
            game = client.get(f"/api/deal/new?level={level}").get_json()
            shown = game["deal"]["difficulty"]
            assert shown["label"] == LEVEL_NAMES[game["deal"]["level"]]
            assert shown["description"] == LEVEL_DESCRIPTIONS[game["deal"]["level"]]
            assert not FRENCH.search(json.dumps(game, ensure_ascii=False))
    finally:
        application.extensions["freecell_service"].shutdown()
