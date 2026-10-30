"""Solveur FreeCell.

Deux stratégies complémentaires sont disponibles :

- une recherche en profondeur ordonnée (« soft DFS »), très efficace en
  pratique et peu gourmande en mémoire ;
- une recherche best-first pondérée (A* non optimal), utile en secours.

Dans les deux cas, la table de transposition repose sur le hash canonique :
les permutations de colonnes et de cellules libres sont fusionnées. Chaque
solution renvoyée est rejouée par le moteur avant d'être acceptée.
"""

from __future__ import annotations

import heapq
import random
import time
from dataclasses import dataclass, field
from typing import Iterable, Literal

from engine.cards import Card
from engine.rules import Move, apply_move, auto_play_safe
from engine.state import State
from solver.heuristics import ordered_children, state_score

SolveStatus = Literal["solved", "unsolvable", "timeout", "limit", "invalid"]
SolveVerdict = Literal["solvable", "unsolvable_proven", "unknown_timeout"]
SearchMethod = Literal["dfs", "best_first", "auto"]


@dataclass(slots=True)
class SolveStats:
    """Statistiques d'une exécution du solveur."""

    algorithm: str = ""
    expanded: int = 0
    generated: int = 0
    max_depth: int = 0
    elapsed: float = 0.0
    timed_out: bool = False
    limit_reached: bool = False

    @property
    def states_per_second(self) -> float:
        """Débit d'exploration, utile pour calibrer la difficulté."""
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
    """Résultat complet d'une résolution."""

    status: SolveStatus
    solution: list[Move] = field(default_factory=list)
    stats: SolveStats = field(default_factory=SolveStats)
    message: str = ""

    @property
    def solved(self) -> bool:
        return self.status == "solved"

    @property
    def solvable(self) -> bool:
        """Vrai si une solution a été trouvée (et non « peut-être »)."""
        return self.status == "solved"

    @property
    def certain(self) -> bool:
        """Vrai si le verdict est certain (solution ou épuisement complet)."""
        return self.status in ("solved", "unsolvable")

    @property
    def verdict(self) -> SolveVerdict:
        """Verdict public en trois états, utilisé par l'API et le coach.

        - ``solvable`` : une solution a été trouvée ;
        - ``unsolvable_proven`` : l'espace de recherche a été épuisé ;
        - ``unknown_timeout`` : délai ou limite atteinte, sans preuve.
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
    """Solveur configurable.

    Args:
        freecells_count: Variante (0 à 4 cellules).
        time_limit: Budget en secondes.
        max_states: Nombre maximal d'états développés.
        method: ``dfs``, ``best_first`` ou ``auto`` (DFS puis best-first).
        safe_foundation_only: Utiliser l'auto-play sécuritaire. Si False,
            le solveur peut monter n'importe quelle carte en fondation.
        weight: Poids de l'heuristique pour la recherche best-first.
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
            raise ValueError("Le nombre de cellules libres doit être compris entre 0 et 4")
        self.freecells_count = freecells_count
        self.time_limit = time_limit
        self.max_states = max_states
        self.method = method
        self.safe_foundation_only = safe_foundation_only
        self.weight = weight

    # ------------------------------------------------------------------
    # API publique
    # ------------------------------------------------------------------
    def solve(self, state: State) -> SolveResult:
        """Résout une position et renvoie une solution validée."""
        if state.freecell_capacity != self.freecells_count:
            # On adapte la variante à l'état reçu, plus sûr que de faire
            # confiance à l'appelant.
            self.freecells_count = state.freecell_capacity
        started = time.monotonic()
        stats = SolveStats()

        if state.is_won:
            return SolveResult(status="solved", solution=[], stats=stats, message="Partie déjà gagnée.")

        if self.method == "dfs":
            result = self._search_dfs(state, started, stats, deadline=started + self.time_limit)
        elif self.method == "best_first":
            result = self._search_best_first(
                state, started, stats, deadline=started + self.time_limit
            )
        else:
            # Première tentative : DFS rapide. Si elle échoue sans prouver
            # l'insolubilité, on consacre le reste du temps à best-first.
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
                message="Solution invalide : le moteur a refusé de la rejouer.",
            )
        return result

    # ------------------------------------------------------------------
    # Recherche DFS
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
                    message="Délai de recherche dépassé.",
                )
            if stats.expanded >= self.max_states:
                stats.limit_reached = True
                return SolveResult(
                    status="limit",
                    stats=stats,
                    message="Limite d'états atteinte.",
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
            # Empiler du moins prometteur au plus prometteur pour que le
            # meilleur coup soit développé immédiatement.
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
            message="Espace de recherche épuisé : aucune solution.",
        )

    # ------------------------------------------------------------------
    # Recherche best-first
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
                    message="Délai de recherche dépassé.",
                )
            if stats.expanded >= self.max_states:
                stats.limit_reached = True
                return SolveResult(
                    status="limit",
                    stats=stats,
                    message="Limite d'états atteinte.",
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
            message="Espace de recherche épuisé : aucune solution.",
        )

    # ------------------------------------------------------------------
    # Outils internes
    # ------------------------------------------------------------------
    def _normalise(self, state: State) -> tuple[State, list[Move]]:
        if not self.safe_foundation_only:
            return state, []
        return auto_play_safe(state)

    def _priority(self, state: State, depth: int) -> float:
        # g + w*h : la partie « profondeur » évite de tourner en rond, tandis
        # que l'heuristique favorise les cartes basses dégagées.
        return depth + self.weight * state_score(state)

    def _solved_result(self, moves: list[Move], stats: SolveStats) -> SolveResult:
        return SolveResult(
            status="solved",
            solution=moves,
            stats=stats,
            message=f"Solution trouvée en {len(moves)} coups.",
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
    """Raccourci fonctionnel autour de ``Solver``."""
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
