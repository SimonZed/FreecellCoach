"""FreeCell solver.

Two complementary strategies are available:

- an ordered depth-first search ("soft DFS"), very effective in practice and
  memory-efficient;
- a weighted best-first search (non-optimal A*), useful as a fallback.

In both cases, the transposition table relies on the canonical hash:
permutations of columns and free cells are merged. Every returned solution is
replayed by the engine before being accepted.
"""

from __future__ import annotations

import heapq
import time
from dataclasses import dataclass, field
from typing import Iterable, Literal

from engine.rules import Move, apply_move, auto_play_safe
from engine.state import State
from solver.heuristics import ordered_children, state_score

SolveStatus = Literal["solved", "unsolvable", "timeout", "limit", "invalid"]
SolveVerdict = Literal["solvable", "unsolvable_proven", "unknown_timeout"]
SearchMethod = Literal["dfs", "best_first", "auto"]


@dataclass(slots=True)
class SolveStats:
    """Statistics for one solver run."""

    algorithm: str = ""
    expanded: int = 0
    generated: int = 0
    max_depth: int = 0
    elapsed: float = 0.0
    timed_out: bool = False
    limit_reached: bool = False

    @property
    def states_per_second(self) -> float:
        """Exploration rate, useful for calibrating difficulty."""
        return self.expanded / self.elapsed if self.elapsed > 0 else 0.0

    def to_dict(self) -> dict[str, object]:
        return {
            "algorithm": self.algorithm,
            "expanded": self.expanded,
            "generated": self.generated,
            "max_depth": self.max_depth,
            "elapsed": round(self.elapsed, 4),
            "timed_out": self.timed_out,
            "limit_reached": self.limit_reached,
        }


@dataclass(slots=True)
class SolveResult:
    """Complete result of a solve run."""

    status: SolveStatus
    solution: list[Move] = field(default_factory=list)
    stats: SolveStats = field(default_factory=SolveStats)
    message: str = ""

    @property
    def solved(self) -> bool:
        return self.status == "solved"

    @property
    def solvable(self) -> bool:
        """True if a solution was found (and not "maybe")."""
        return self.status == "solved"

    @property
    def certain(self) -> bool:
        """True if the verdict is certain (solution or complete exhaustion)."""
        return self.status in ("solved", "unsolvable")

    @property
    def verdict(self) -> SolveVerdict:
        """Public three-state verdict, used by the API and the coach.

        - ``solvable``: a solution was found;
        - ``unsolvable_proven``: the search space was exhausted;
        - ``unknown_timeout``: time or state limit reached, without proof.
        """
        if self.status == "solved":
            return "solvable"
        if self.status == "unsolvable":
            return "unsolvable_proven"
        return "unknown_timeout"

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "verdict": self.verdict,
            "message": self.message,
            "moves": [move.to_dict() for move in self.solution],
            "move_count": len(self.solution),
            "stats": self.stats.to_dict(),
        }


@dataclass(slots=True)
class _Node:
    state: State
    parent: "_Node | None" = None
    segment: tuple[Move, ...] = ()
    depth: int = 0

    def path(self) -> list[Move]:
        segments: list[tuple[Move, ...]] = []
        node: _Node | None = self
        while node is not None and node.parent is not None:
            segments.append(node.segment)
            node = node.parent
        result: list[Move] = []
        for segment in reversed(segments):
            result.extend(segment)
        return result


class Solver:
    """Configurable solver.

    Args:
        freecells_count: Variant (0 to 4 cells).
        time_limit: Budget in seconds.
        max_states: Maximum number of expanded states.
        method: ``dfs``, ``best_first`` or ``auto`` (DFS then best-first).
        safe_foundation_only: Use safe auto-play. If False, the solver may
            move any card to the foundation.
        weight: Heuristic weight for the best-first search.
    """

    def __init__(
        self,
        freecells_count: int = 4,
        *,
        time_limit: float = 10.0,
        max_states: int = 250_000,
        method: SearchMethod = "auto",
        safe_foundation_only: bool = True,
        weight: float = 1.8,
    ) -> None:
        if not 0 <= freecells_count <= 4:
            raise ValueError("The number of free cells must be between 0 and 4")
        self.freecells_count = freecells_count
        self.time_limit = time_limit
        self.max_states = max_states
        self.method = method
        self.safe_foundation_only = safe_foundation_only
        self.weight = weight

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def solve(self, state: State) -> SolveResult:
        """Solve a position and return a validated solution."""
        if state.freecell_capacity != self.freecells_count:
            # Adapt the variant to the received state, safer than trusting
            # the caller.
            self.freecells_count = state.freecell_capacity
        started = time.monotonic()
        stats = SolveStats()

        if state.is_won:
            return SolveResult(status="solved", solution=[], stats=stats, message="Game already won.")

        if self.method == "dfs":
            result = self._search_dfs(state, started, stats, deadline=started + self.time_limit)
        elif self.method == "best_first":
            result = self._search_best_first(
                state, started, stats, deadline=started + self.time_limit
            )
        else:
            # First attempt: fast DFS. If it fails without proving
            # unsolvability, spend the remaining time on best-first.
            split = started + self.time_limit * 0.65
            result = self._search_dfs(state, started, stats, deadline=split)
            if result.status not in ("solved", "unsolvable"):
                stats.elapsed = time.monotonic() - started
                result = self._search_best_first(
                    state,
                    started,
                    stats,
                    deadline=started + self.time_limit,
                )

        stats.elapsed = time.monotonic() - started
        result.stats = stats
        if result.status == "solved" and not self._validate_solution(state, result.solution):
            result = SolveResult(
                status="invalid",
                stats=stats,
                message="Invalid solution: the engine refused to replay it.",
            )
        return result

    # ------------------------------------------------------------------
    # DFS search
    # ------------------------------------------------------------------
    def _search_dfs(
        self,
        state: State,
        started: float,
        stats: SolveStats,
        *,
        deadline: float,
    ) -> SolveResult:
        stats.algorithm = "dfs"
        start, prelude = self._normalise(state)
        if start.is_won:
            return self._solved_result(prelude, stats)

        root = _Node(start)
        stack: list[_Node] = [root]
        enqueued: set[bytes] = {start.canonical_key()}
        closed: set[bytes] = set()
        stats.expanded = 0
        stats.generated = 0

        while stack:
            if stats.expanded % 128 == 0 and time.monotonic() >= deadline:
                stats.timed_out = True
                return SolveResult(
                    status="timeout",
                    stats=stats,
                    message="Search time limit exceeded.",
                )
            if stats.expanded >= self.max_states:
                stats.limit_reached = True
                return SolveResult(
                    status="limit",
                    stats=stats,
                    message="State limit reached.",
                )

            node = stack.pop()
            key = node.state.canonical_key()
            enqueued.discard(key)
            if key in closed:
                continue
            closed.add(key)
            stats.expanded += 1
            stats.max_depth = max(stats.max_depth, node.depth)

            if node.state.is_won:
                return self._solved_result(prelude + node.path(), stats)

            children = ordered_children(
                node.state, safe_foundation_only=self.safe_foundation_only
            )
            stats.generated += len(children)
            # Push from least to most promising so the best move is expanded
            # immediately.
            for priority, _move, child, segment in reversed(children):
                child_key = child.canonical_key()
                if child_key in closed or child_key in enqueued:
                    continue
                child_node = _Node(
                    state=child,
                    parent=node,
                    segment=segment,
                    depth=node.depth + len(segment),
                )
                if child.is_won:
                    return self._solved_result(prelude + child_node.path(), stats)
                enqueued.add(child_key)
                stack.append(child_node)

        return SolveResult(
            status="unsolvable",
            stats=stats,
            message="Search space exhausted: no solution.",
        )

    # ------------------------------------------------------------------
    # Best-first search
    # ------------------------------------------------------------------
    def _search_best_first(
        self,
        state: State,
        started: float,
        stats: SolveStats,
        *,
        deadline: float,
    ) -> SolveResult:
        stats.algorithm = "best_first"
        start, prelude = self._normalise(state)
        if start.is_won:
            return self._solved_result(prelude, stats)

        root = _Node(start)
        counter = 0
        heap: list[tuple[float, int, int, _Node]] = [
            (self._priority(root.state, 0), 0, counter, root)
        ]
        closed: set[bytes] = set()
        enqueued: set[bytes] = {start.canonical_key()}
        stats.expanded = 0
        stats.generated = 0

        while heap:
            if stats.expanded % 128 == 0 and time.monotonic() >= deadline:
                stats.timed_out = True
                return SolveResult(
                    status="timeout",
                    stats=stats,
                    message="Search time limit exceeded.",
                )
            if stats.expanded >= self.max_states:
                stats.limit_reached = True
                return SolveResult(
                    status="limit",
                    stats=stats,
                    message="State limit reached.",
                )

            _f, _tie, _counter, node = heapq.heappop(heap)
            key = node.state.canonical_key()
            enqueued.discard(key)
            if key in closed:
                continue
            closed.add(key)
            stats.expanded += 1
            stats.max_depth = max(stats.max_depth, node.depth)

            children = ordered_children(
                node.state, safe_foundation_only=self.safe_foundation_only
            )
            stats.generated += len(children)
            for _priority, _move, child, segment in children:
                child_key = child.canonical_key()
                if child_key in closed or child_key in enqueued:
                    continue
                child_node = _Node(
                    state=child,
                    parent=node,
                    segment=segment,
                    depth=node.depth + len(segment),
                )
                if child.is_won:
                    return self._solved_result(prelude + child_node.path(), stats)
                counter += 1
                enqueued.add(child_key)
                heapq.heappush(
                    heap,
                    (
                        self._priority(child, child_node.depth),
                        counter,
                        counter,
                        child_node,
                    ),
                )

        return SolveResult(
            status="unsolvable",
            stats=stats,
            message="Search space exhausted: no solution.",
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _normalise(self, state: State) -> tuple[State, list[Move]]:
        if not self.safe_foundation_only:
            return state, []
        return auto_play_safe(state)

    def _priority(self, state: State, depth: int) -> float:
        # g + w*h: the depth part avoids going in circles, while the
        # heuristic favors exposed low cards.
        return depth + self.weight * state_score(state)

    def _solved_result(self, moves: list[Move], stats: SolveStats) -> SolveResult:
        return SolveResult(
            status="solved",
            solution=moves,
            stats=stats,
            message=f"Solution found in {len(moves)} moves.",
        )

    @staticmethod
    def _validate_solution(state: State, moves: Iterable[Move]) -> bool:
        current = state
        for move in moves:
            try:
                current = apply_move(current, move)
            except Exception:
                return False
        return current.is_won


def solve_state(
    state: State,
    *,
    time_limit: float = 10.0,
    max_states: int = 250_000,
    method: SearchMethod = "auto",
    freecells_count: int | None = None,
) -> SolveResult:
    """Functional shortcut around ``Solver``."""
    solver = Solver(
        freecells_count=state.freecell_capacity if freecells_count is None else freecells_count,
        time_limit=time_limit,
        max_states=max_states,
        method=method,
    )
    return solver.solve(state)


__all__ = [
    "SearchMethod",
    "SolveResult",
    "SolveStats",
    "SolveStatus",
    "SolveVerdict",
    "Solver",
    "solve_state",
]
