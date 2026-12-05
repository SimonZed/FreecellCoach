"""Difficulty calibration on a sample of deals.

Purpose
-------
Compute each deal's difficulty score, propose midpoint thresholds and write
the calibration data.

Inputs
------
Microsoft deal range (``--start``/``--count``) or random seeds
(``--random-seeds``). The solver is required.

Outputs
-------
By default ``data/calibration_1000.json`` and its neighboring CSV. This file
stays in ``data/`` because it is used by the game's difficulty calculation.

Usage
-----
    python tools/calibrate_difficulty.py --count 1000 --jobs 4 \
        --output data/calibration_1000.json

The script can take several minutes: every deal is solved with 4 cells, then
tested with 0, 1, 2 and 3 cells.

Calibration targets an exact 20 / 25 / 25 / 20 / 10 % distribution: each
threshold is the midpoint between the two scores surrounding cumulative ranks
200, 450, 700 and 900.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.deals import Deal
from solver import solve
from solver.difficulty import assess_deal

TARGET_DISTRIBUTION = (20, 25, 25, 20, 10)


def _assess_one(args: tuple[int, bool, float, float]) -> dict:
    number, random_seeds, time_limit, variant_time = args
    deal = Deal.from_random(number) if random_seeds else Deal.from_ms(number)
    try:
        state = deal.initial_state()
        result = solve(state, time_limit=time_limit)
        report = assess_deal(
            deal,
            time_limit=time_limit,
            variant_time_limit=variant_time,
            main_result=result,
        )
        return {
            "deal": deal.identifier,
            "source": deal.source,
            "number": deal.number,
            "seed": deal.seed,
            "level_current": report.level,
            "label": report.label,
            "score": round(report.score, 2),
            "score_exact": round(report.score, 6),
            "min_freecells": report.min_freecells,
            "solver_expanded": report.solver_expanded,
            "solver_elapsed": round(report.solver_elapsed, 3),
            "solution_length": report.solution_length,
            "buried_score": round(report.buried_score, 2),
            "buried_percentile": round(
                float(report.components.get("buried_percentile", 0.0)), 6
            ),
            "components": {
                key: round(value, 4) for key, value in report.components.items()
            },
            "solvable": report.solvable,
            "message": report.message,
        }
    except Exception as exc:  # pragma: no cover - diagnostic
        return {
            "deal": deal.identifier,
            "source": deal.source,
            "number": deal.number,
            "seed": deal.seed,
            "level_current": None,
            "score": None,
            "solvable": False,
            "message": f"{type(exc).__name__}: {exc}",
        }


def _thresholds_at_targets(
    values: list[float], distribution: tuple[int, ...] = TARGET_DISTRIBUTION
) -> tuple[float, float, float, float]:
    """Midpoint thresholds to obtain exactly the target distribution.

    Cumulative ranks are 200, 450, 700 and 900 deals out of 1,000. When two
    consecutive scores are equal, the midpoint equals that score; the exact
    distribution is then not guaranteed, which is reported by the observed
    distribution in the output file.
    """
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return (0.0, 0.0, 0.0, 0.0)
    total = len(ordered)
    thresholds: list[float] = []
    cumulative = 0
    for percentage in distribution[:-1]:
        cumulative += percentage
        index = max(1, min(total - 1, round(cumulative * total / 100.0)))
        lower, upper = ordered[index - 1], ordered[index]
        thresholds.append(lower if lower == upper else (lower + upper) / 2.0)
    return tuple(round(value, 4) for value in thresholds)  # type: ignore[return-value]


def _level_from_thresholds(score: float, thresholds: tuple[float, float, float, float]) -> int:
    if score < thresholds[0]:
        return 1
    if score < thresholds[1]:
        return 2
    if score < thresholds[2]:
        return 3
    if score < thresholds[3]:
        return 4
    return 5


def main() -> None:
    parser = argparse.ArgumentParser(description="Calibrate levels on a sample.")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--start", type=int, default=1, help="First Microsoft deal number.")
    parser.add_argument("--random-seeds", action="store_true", help="Use random seeds.")
    parser.add_argument("--time-limit", type=float, default=10.0)
    parser.add_argument("--variant-time", type=float, default=1.6)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--output", default="data/calibration.json")
    args = parser.parse_args()

    rows: list[dict] = []
    started = time.monotonic()
    jobs = max(1, args.jobs)
    tasks = [
        (args.start + index, args.random_seeds, args.time_limit, args.variant_time)
        for index in range(args.count)
    ]
    if jobs == 1:
        for index, task in enumerate(tasks, start=1):
            row = _assess_one(task)
            rows.append(row)
            _print_progress(row, index, args.count)
    else:
        with ProcessPoolExecutor(max_workers=jobs) as executor:
            futures = {executor.submit(_assess_one, task): task for task in tasks}
            completed = 0
            for future in as_completed(futures):
                completed += 1
                row = future.result()
                rows.append(row)
                _print_progress(row, completed, args.count)

    rows.sort(key=lambda row: row["number"] if row["number"] is not None else 0)
    # Thresholds are computed on unrounded scores: rounding before comparing
    # would move deals located less than 0.005 from a threshold.
    valid_scores = [
        float(row.get("score_exact", row["score"]))
        for row in rows
        if row.get("score") is not None
    ]
    thresholds = (
        _thresholds_at_targets(valid_scores)
        if valid_scores
        else (0.0, 0.0, 0.0, 0.0)
    )
    distribution: Counter[int] = Counter()
    for row in rows:
        if row.get("score") is None:
            continue
        exact_score = float(row.get("score_exact", row["score"]))
        row["level_proposed"] = _level_from_thresholds(exact_score, thresholds)
        distribution[row["level_proposed"]] += 1

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {
                "version": 2,
                "count": len(rows),
                "thresholds": list(thresholds),
                "target_distribution": list(TARGET_DISTRIBUTION),
                "distribution_current": dict(sorted(Counter(row.get("level_current") for row in rows if row.get("level_current")).items())),
                "distribution_proposed": dict(sorted(distribution.items())),
                "levels": dict(sorted(Counter(row.get("level_current") for row in rows if row.get("level_current")).items())),
                "rows": rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    csv_path = output.with_suffix(".csv")
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else [])
        writer.writeheader()
        writer.writerows(rows)

    print()
    print("Proposed thresholds (score <):", thresholds)
    print("Proposed distribution:", dict(sorted(distribution.items())))
    print("Current distribution:", dict(sorted(Counter(row.get("level_current") for row in rows if row.get("level_current")).items())))
    print("Duration:", round(time.monotonic() - started, 1), "s")
    if valid_scores:
        print("Mean score:", round(statistics.mean(valid_scores), 2))
    print("Wrote:", output.resolve(), "and", csv_path.resolve())


def _print_progress(row: dict, index: int, total: int) -> None:
    if row.get("score") is None:
        print(f"[{index}/{total}] {row.get('deal')} -> ERROR: {row.get('message')}", flush=True)
    else:
        print(
            f"[{index}/{total}] {row['deal']} -> score {row['score']:.1f}, "
            f"min {row['min_freecells']} cells, current level {row['level_current']}",
            flush=True,
        )


if __name__ == "__main__":
    main()
