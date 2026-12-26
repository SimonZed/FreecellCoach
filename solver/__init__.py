"""Solver entry point: fc-solve when available, otherwise Python."""

from __future__ import annotations

from engine.state import State
from solver.fcsolve import available as fcsolve_available
from solver.fcsolve import solve_with_fcsolve
from solver.solver import SolveResult, Solver, solve_state

__all__ = [
    "SolveResult",
    "Solver",
    "fcsolve_available",
    "solve",
    "solve_state",
]


def solve(
    state: State,
    *,
    time_limit: float = 10.0,
    max_states: int = 250_000,
    prefer_fcsolve: bool = True,
    method: str = "auto",
) -> SolveResult:
    """Solve a position with the best available engine.

    The C solver is used first because it is much faster and can prove
    unsolvability. The Python solver remains the portable fallback.

    The moves returned are valid from ``state.compact_freecells()``.
    """
    state = state.compact_freecells()
    if prefer_fcsolve and fcsolve_available():
        result = solve_with_fcsolve(state, time_limit=time_limit, method=method)
        if result is not None and result.status != "invalid":
            return result
    return Solver(
        freecells_count=state.freecell_capacity,
        time_limit=time_limit,
        max_states=max_states,
        method="auto" if method == "auto" else method,  # type: ignore[arg-type]
    ).solve(state)
