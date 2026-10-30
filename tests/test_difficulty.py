"""Tests de la calibration de difficulté."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from engine.deals import Deal
from solver.difficulty import (
    LEVEL_THRESHOLDS,
    buried_component,
    buried_percentile,
    buried_reference,
    compute_score,
    level_from_score,
    state_with_freecells,
)

ROOT = Path(__file__).resolve().parent.parent


def test_calibrated_thresholds() -> None:
    assert LEVEL_THRESHOLDS == (32.3616, 41.3956, 48.0506, 70.3259)
    assert level_from_score(0) == 1
    assert level_from_score(32.3615) == 1
    assert level_from_score(32.3616) == 2
    assert level_from_score(41.3955) == 2
    assert level_from_score(41.3956) == 3
    assert level_from_score(48.0505) == 3
    assert level_from_score(48.0506) == 4
    assert level_from_score(70.3258) == 4
    assert level_from_score(70.3259) == 5
    assert level_from_score(100) == 5


def test_buried_component_uses_midrank_percentile() -> None:
    reference = (10.0, 20.0, 20.0, 30.0)
    assert buried_percentile(5.0, reference) == 0.0
    assert buried_percentile(20.0, reference) == 0.5
    assert buried_percentile(99.0, reference) == 1.0
    assert buried_component(20.0, reference) == 6.0
    assert buried_component(99.0, reference) == 12.0


def test_buried_reference_is_the_calibration_distribution() -> None:
    reference = buried_reference()
    assert len(reference) == 1000
    assert reference == tuple(sorted(reference))


def test_buried_percentile_is_not_saturated() -> None:
    data = json.loads((ROOT / "data" / "calibration_1000.json").read_text(encoding="utf-8"))
    values = [
        buried_component(float(row["buried_score"]))
        for row in data["rows"]
        if row.get("buried_score") is not None
    ]
    assert max(values) - min(values) > 10


def test_calibration_distribution_matches_target() -> None:
    data = json.loads((ROOT / "data" / "calibration_1000.json").read_text(encoding="utf-8"))
    assert data["thresholds"] == list(LEVEL_THRESHOLDS)
    levels = Counter()
    for row in data["rows"]:
        if row.get("buried_score") is None or row.get("score") is None:
            continue
        score, _ = compute_score(
            int(row["min_freecells"]),
            int(row["solver_expanded"]),
            float(row["buried_score"]),
            int(row["solution_length"]),
        )
        levels[level_from_score(score)] += 1
    assert levels == Counter({1: 200, 2: 250, 3: 250, 4: 200, 5: 100})
    assert data["distribution_current"] == {"1": 200, "2": 250, "3": 250, "4": 200, "5": 100}


def test_state_with_freecells_variants() -> None:
    state = Deal.from_ms(2).initial_state()
    two = state_with_freecells(state, 2)
    assert two is not None
    assert two.freecell_capacity == 2
    assert state_with_freecells(state, 5) is None
    assert state_with_freecells(state, -1) is None


def test_calibration_file_is_documented() -> None:
    path = ROOT / "data" / "calibration_1000.json"
    assert path.is_file()
    assert path.stat().st_size > 1000
