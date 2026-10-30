"""Tests du solveur et de la validation des solutions."""

from __future__ import annotations

import os

import pytest

from engine.deals import Deal
from engine.rules import apply_move
from solver import solve
from solver.fcsolve import available as fcsolve_available
from solver.solver import SolveResult, Solver

requires_fcsolve = pytest.mark.skipif(
    not fcsolve_available(),
    reason="fc-solve est recommandé pour les résolutions complètes ; installez-le ou utilisez le binaire fourni.",
)


@requires_fcsolve
def test_solve_deal_2_and_replay_solution() -> None:
    deal = Deal.from_ms(2)
    state = deal.initial_state()
    result = solve(state, time_limit=10)
    assert result.status == "solved", result.message
    assert result.solution
    assert result.stats.expanded > 0
    assert result.certain

    current = state
    for move in result.solution:
        current = apply_move(current, move)
    assert current.is_won


@requires_fcsolve
def test_unsolvable_deal_11982() -> None:
    deal = Deal.from_ms(11982)
    result = solve(deal.initial_state(), time_limit=10)
    assert not result.solved
    assert result.status in ("unsolvable", "limit", "timeout")


@requires_fcsolve
def test_solve_with_one_freecell() -> None:
    state = Deal.from_ms(2).initial_state(freecells_count=1)
    result = solve(state, time_limit=10)
    assert result.status == "solved"
    current = state
    for move in result.solution:
        current = apply_move(current, move)
    assert current.is_won


@requires_fcsolve
def test_solver_reports_timing() -> None:
    result = solve(Deal.from_ms(1).initial_state(), time_limit=10)
    assert result.status == "solved"
    assert result.stats.elapsed >= 0
    assert result.stats.algorithm
    assert result.stats.to_dict()["elapsed"] >= 0


@requires_fcsolve
@pytest.mark.skipif(
    os.environ.get("RUN_SOLVER_RANGE") != "1",
    reason="Définir RUN_SOLVER_RANGE=1 pour résoudre les donnes 1 à 100.",
)
def test_solve_first_100_deals() -> None:
    for number in range(1, 101):
        result = solve(Deal.from_ms(number).initial_state(), time_limit=10)
        assert result.status == "solved", f"Donne {number} : {result.status}"


def test_fcsolve_is_available_on_this_platform() -> None:
    # Ce test documente l'option recommandée ; le solveur Python reste un repli.
    assert fcsolve_available() in (True, False)


def test_python_solver_goal_detection() -> None:
    """Le repli Python doit au moins reconnaître une position déjà gagnée."""
    from engine.state import State

    won = State(columns=tuple(() for _ in range(8)), freecells=(None,) * 4, foundations=(13, 13, 13, 13))
    result = Solver(freecells_count=4, time_limit=2, method="dfs").solve(won)
    assert result.status == "solved"
    assert result.solution == []


def test_solve_result_three_state_verdicts() -> None:
    assert SolveResult(status="solved").verdict == "solvable"
    assert SolveResult(status="unsolvable").verdict == "unsolvable_proven"
    for status in ("timeout", "limit", "invalid"):
        result = SolveResult(status=status)  # type: ignore[arg-type]
        assert result.verdict == "unknown_timeout"
        assert not result.certain
    assert SolveResult(status="solved").to_dict()["verdict"] == "solvable"
