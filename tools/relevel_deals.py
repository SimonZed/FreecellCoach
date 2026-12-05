"""Recompute stored scores and levels with the current formula.

Run after changing ``solver/difficulty.py`` or after a calibration:

    python tools/relevel_deals.py --db data/freecell.db

The script reads the raw features already stored in
``solver_stats.difficulty`` (``min_freecells``, ``solver_expanded``,
``buried_score``, ``solution_length``), recomputes the full score through
``compute_score()`` and then updates ``difficulty_score``, ``level`` and the
``difficulty`` block of the statistics. The solver is not run again.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from db.repository import Database
from solver.difficulty import (
    LEVEL_DESCRIPTIONS,
    LEVEL_NAMES,
    compute_score,
    level_from_score,
)


def _feature(difficulty: dict, solve: dict, row: dict, key: str, default=None):
    """Find a raw feature in the difficulty block or the SQL row."""
    for source in (difficulty, solve):
        if key in source and source[key] is not None:
            return source[key]
    if key in row.keys():
        value = row[key]
        return value if value is not None else default
    return default


def relevel(database: Database, *, dry_run: bool = False) -> dict[int, int]:
    counts: dict[int, int] = {}
    with database.connect() as connection:
        rows = connection.execute(
            "SELECT id, level, difficulty_score, min_freecells, solution_length, "
            "seed, solver_stats FROM deals"
        ).fetchall()
        for row in rows:
            if row["seed"] and str(row["seed"]).startswith("import:"):
                continue
            stats = json.loads(row["solver_stats"] or "{}")
            difficulty = stats.get("difficulty") or {}
            solve = stats.get("solve") or {}
            min_cells = _feature(difficulty, solve, row, "min_freecells")
            expanded = _feature(difficulty, solve, row, "solver_expanded", 0)
            buried_score = _feature(difficulty, solve, row, "buried_score")
            solution_length = _feature(
                difficulty, solve, row, "solution_length", row["solution_length"] or 0
            )
            if min_cells is None or buried_score is None:
                continue
            score, components = compute_score(
                int(min_cells),
                int(expanded or 0),
                float(buried_score),
                int(solution_length or 0),
            )
            level = level_from_score(score)
            counts[level] = counts.get(level, 0) + 1

            if "score_v1" not in difficulty:
                old_score = difficulty.get("score")
                difficulty["score_v1"] = (
                    row["difficulty_score"] if old_score is None else old_score
                )
            difficulty["score"] = round(score, 2)
            difficulty["level"] = level
            difficulty["label"] = LEVEL_NAMES[level]
            difficulty["description"] = LEVEL_DESCRIPTIONS[level]
            difficulty["components"] = {
                key: round(value, 4) for key, value in components.items()
            }
            old_rationale = list(difficulty.get("rationale") or [])
            verdict_line = next(
                (
                    line.replace(
                        "Verdicts par nombre de cellules",
                        "Verdicts by cell count",
                    )
                    for line in old_rationale
                    if line.startswith(
                        ("Verdicts by cell count", "Verdicts par nombre de cellules")
                    )
                ),
                None,
            )
            rationale = [
                f"Solvable with {int(min_cells)} free cell(s)",
                f"{int(expanded or 0)} states explored",
                f"{int(solution_length or 0)} moves in the solution",
                (
                    f"Raw low-card depth: {float(buried_score):.1f} "
                    f"(percentile {components['buried_percentile']:.3f})"
                ),
            ]
            if verdict_line:
                rationale.append(verdict_line)
            rationale.append(
                "Level recalibrated on Microsoft deals 1–1000 "
                "(buried normalized by percentile)"
            )
            difficulty["rationale"] = rationale
            stats["difficulty"] = difficulty
            if not dry_run:
                connection.execute(
                    "UPDATE deals SET level = ?, difficulty_score = ?, solver_stats = ? "
                    "WHERE id = ?",
                    (
                        level,
                        score,
                        json.dumps(stats, ensure_ascii=False),
                        row["id"],
                    ),
                )
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recompute stored deal scores and levels."
    )
    parser.add_argument("--db", default=None, help="Working database (default: data/freecell.db).")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.db is None:
        config.ensure_working_database()
    database = Database(args.db)
    database.init_schema()
    counts = relevel(database, dry_run=args.dry_run)
    print("Recomputed levels:", dict(sorted(counts.items())))
    if args.dry_run:
        print("Dry-run mode: no writes.")


if __name__ == "__main__":
    main()
