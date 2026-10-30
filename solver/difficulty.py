"""Calcul objectif et reproductible de la difficulté d'une donne.

Le critère principal est le **nombre minimal de cellules libres** avec lequel
la donne reste soluble. Il est complété par l'effort du solveur, la profondeur
des cartes basses et la longueur de la solution.

Les seuils sont calibrés pour donner cinq classes utiles à l'entraînement ;
le script ``tools/calibrate_difficulty.py`` permet de les ajuster sur un
échantillon de 1 000 donnes.
"""

from __future__ import annotations

import json
import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable, Sequence

import config
from coach.analyzer import analyze
from engine.deals import Deal
from engine.rules import Move
from engine.state import State
from solver import solve

BURIED_MAX = 12.0
_CALIBRATION_PATH = config.BASE_DIR / "data" / "calibration_1000.json"


@lru_cache(maxsize=1)
def buried_reference() -> tuple[float, ...]:
    """Distribution de référence des ``buried_score`` bruts (MS 1–1000).

    Le fichier ``data/calibration_1000.json`` est la source de la
    normalisation par percentile. Il est chargé une seule fois par processus.
    """
    try:
        data = json.loads(_CALIBRATION_PATH.read_text(encoding="utf-8"))
        values = [
            float(row["buried_score"])
            for row in data.get("rows", [])
            if row.get("buried_score") is not None
        ]
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return ()
    return tuple(sorted(values))


def buried_percentile(raw_score: float, reference: Sequence[float] | None = None) -> float:
    """Rang percentile du ``buried_score`` brut, dans [0, 1].

    Formule du rang moyen :
    ``(nombre de valeurs strictement inférieures + moitié des égalités) / N``.
    Les égalités partagent donc le même percentile.
    """
    values = tuple(reference) if reference is not None else buried_reference()
    if not values:
        # Repli si le fichier de calibration n'est pas disponible : échelle
        # linéaire approximative, plafonnée par ``BURIED_MAX``.
        return min(1.0, max(0.0, float(raw_score) / 30.0))
    ordered = sorted(float(value) for value in values)
    raw = float(raw_score)
    left = bisect_left(ordered, raw)
    right = bisect_right(ordered, raw)
    return (left + (right - left) / 2.0) / len(ordered)


def buried_component(raw_score: float, reference: Sequence[float] | None = None) -> float:
    """Composante enfouissement normalisée : ``12 × percentile``, plafonnée."""
    return min(BURIED_MAX, BURIED_MAX * buried_percentile(raw_score, reference))


def compute_score(
    min_freecells: int,
    expanded: int,
    buried_score: float,
    solution_length: int,
) -> tuple[float, dict[str, float]]:
    """Calcule le score et ses composantes détaillées.

    Composantes :
    - ``base`` : 0, 25, 50 ou 76 selon le minimum de cellules (0/1 → 0) ;
    - ``effort`` : ``min(18, log10(max(1, expanded)) × 3.5)`` ;
    - ``buried`` : ``12 × percentile(buried_score)``, percentile empirique
      calculé sur les 1 000 donnes MS de ``data/calibration_1000.json`` ;
    - ``length`` : ``min(8, max(0, (solution_length - 100) / 15))``.
    """
    base = {0: 0.0, 1: 0.0, 2: 25.0, 3: 50.0, 4: 76.0}.get(min_freecells, 76.0)
    effort = min(18.0, math.log10(max(1, expanded)) * 3.5)
    percentile = buried_percentile(buried_score)
    buried = min(BURIED_MAX, BURIED_MAX * percentile)
    length = min(8.0, max(0.0, (solution_length - 100) / 15.0))
    raw_score = base + effort + buried + length
    score = min(100.0, raw_score)
    return score, {
        "base": base,
        "effort": effort,
        "buried": buried,
        "buried_percentile": percentile,
        "length": length,
        "raw_score": raw_score,
    }

LEVEL_NAMES = {
    1: "Débutant",
    2: "Intermédiaire",
    3: "Confirmé",
    4: "Avancé",
    5: "Expert",
}

LEVEL_DESCRIPTIONS = {
    1: "Donne très guidée : les cartes basses sont accessibles.",
    2: "Donne accessible : quelques manœuvres de déblocage.",
    3: "Donne soutenue : il faut planifier et économiser ses cellules.",
    4: "Donne exigeante : les cartes basses sont profondes.",
    5: "Donne experte : ressources rares et effort de recherche élevé.",
}


@dataclass(slots=True)
class DifficultyReport:
    """Verdict de difficulté et données de calibration."""

    level: int
    label: str
    score: float
    min_freecells: int
    solution_length: int
    solver_expanded: int
    solver_elapsed: float
    buried_score: float
    rationale: list[str] = field(default_factory=list)
    solution: list[Move] = field(default_factory=list)
    statistics: dict[str, object] = field(default_factory=dict)
    components: dict[str, float] = field(default_factory=dict)
    solvable: bool = True
    message: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "level": self.level,
            "label": self.label,
            "description": LEVEL_DESCRIPTIONS[self.level],
            "score": round(self.score, 2),
            "min_freecells": self.min_freecells,
            "solution_length": self.solution_length,
            "solver_expanded": self.solver_expanded,
            "solver_elapsed": round(self.solver_elapsed, 3),
            "buried_score": round(self.buried_score, 2),
            "components": {key: round(value, 4) for key, value in self.components.items()},
            "rationale": self.rationale,
            "solvable": self.solvable,
            "message": self.message,
        }


def state_with_freecells(state: State, count: int) -> State | None:
    """Adapte une position à une variante de 0 à 4 cellules.

    Retourne None si la réduction demandée obligerait à déplacer une carte
    actuellement en cellule libre.
    """
    if not 0 <= count <= 4:
        return None
    cards = [card for card in state.freecells if card is not None]
    if len(cards) > count:
        return None
    freecells = tuple(cards + [None] * (count - len(cards)))
    return State(columns=state.columns, freecells=freecells, foundations=state.foundations)


def _min_freecells(
    state: State,
    *,
    time_limit: float = 1.4,
    solve_fn: Callable[[State], object] = solve,
) -> tuple[int, dict[int, str]]:
    """Trouve le minimum de cellules, sans tester inutilement la variante 0.

    Tester 1 cellule d'abord est plus efficace : si la donne échoue avec
    1 cellule, elle ne peut pas réussir avec 0 (moins de ressources). Le test
    0 n'est donc lancé que lorsqu'il peut changer le résultat, c'est-à-dire
    quand la variante 1 cellule est soluble.
    """
    verdicts: dict[int, str] = {}
    solved_one = False
    for count in (1, 2, 3):
        variant = state_with_freecells(state, count)
        if variant is None:
            verdicts[count] = "unavailable"
            continue
        result = solve_fn(variant)
        status = getattr(result, "status", "invalid")
        verdicts[count] = status
        if status == "solved":
            if count == 1:
                solved_one = True
                break
            verdicts[0] = "implied_unsolvable"
            return count, verdicts
    if not solved_one:
        verdicts[0] = "implied_unsolvable"
        return 4, verdicts

    zero = state_with_freecells(state, 0)
    if zero is None:
        verdicts[0] = "unavailable"
        return 1, verdicts
    zero_result = solve_fn(zero)
    zero_status = getattr(zero_result, "status", "invalid")
    verdicts[0] = zero_status
    return (0 if zero_status == "solved" else 1), verdicts


def _score(
    min_freecells: int,
    expanded: int,
    buried_score: float,
    solution_length: int,
) -> tuple[float, list[str], dict[str, float]]:
    score, components = compute_score(min_freecells, expanded, buried_score, solution_length)
    rationale = [
        f"Solvable avec {min_freecells} cellule(s) libre(s)",
        f"{expanded} états explorés",
        f"{solution_length} coups dans la solution",
        f"Profondeur brute des cartes basses : {buried_score:.1f} "
        f"(percentile {components['buried_percentile']:.3f})",
    ]
    return score, rationale, components


#: Seuils calibrés sur les donnes Microsoft 1–1000 (échantillon complet).
#: Chaque seuil est le mi-point entre deux scores consécutifs aux rangs
#: 200, 450, 700 et 900, ce qui donne exactement 200 / 250 / 250 / 200 / 100
#: donnes, soit 20 / 25 / 25 / 20 / 10 %. ``score < seuil`` détermine le
#: niveau ; le dernier palier est Expert.
LEVEL_THRESHOLDS: tuple[float, float, float, float] = (32.3616, 41.3956, 48.0506, 70.3259)


def level_from_score(score: float) -> int:
    """Convertit le score 0-100 en niveau 1-5.

    Seuils calibrés par quantiles sur les donnes Microsoft 1–1000 afin
    d'obtenir une répartition proche de 20 / 25 / 25 / 20 / 10 %.
    """
    if score < LEVEL_THRESHOLDS[0]:
        return 1
    if score < LEVEL_THRESHOLDS[1]:
        return 2
    if score < LEVEL_THRESHOLDS[2]:
        return 3
    if score < LEVEL_THRESHOLDS[3]:
        return 4
    return 5


def assess_deal(
    deal: Deal,
    *,
    time_limit: float = 10.0,
    variant_time_limit: float = 2.0,
    solve_fn: Callable[[State], object] | None = None,
    main_result: object | None = None,
) -> DifficultyReport:
    """Calcule la difficulté d'une donne et renvoie aussi sa solution."""
    state = deal.initial_state(freecells_count=4)
    solver = solve_fn or (lambda s: solve(s, time_limit=time_limit))
    variant_base = solve_fn or (lambda s: solve(s, time_limit=variant_time_limit))

    def variant_solver(candidate: State) -> object:
        result = variant_base(candidate)
        # Un timeout de variante ne doit pas faire croire que la donne exige
        # plus de cellules qu'en réalité. On retente une fois avec un budget
        # plus large ; les verdicts d'insolubilité, eux, sont conservés.
        if getattr(result, "status", None) in ("timeout", "limit"):
            retry = solve(candidate, time_limit=max(variant_time_limit * 2.0, 3.0))
            return retry
        return result

    main = main_result if main_result is not None else solver(state)
    status = getattr(main, "status", "invalid")
    if status != "solved":
        return DifficultyReport(
            level=5,
            label=LEVEL_NAMES[5],
            score=100.0,
            min_freecells=4,
            solution_length=0,
            solver_expanded=int(getattr(getattr(main, "stats", None), "expanded", 0) or 0),
            solver_elapsed=float(getattr(getattr(main, "stats", None), "elapsed", 0.0) or 0.0),
            buried_score=0.0,
            rationale=[],
            solvable=False,
            message=getattr(main, "message", "Non résolue"),
        )

    stats = getattr(main, "stats", None)
    expanded = int(getattr(stats, "expanded", 0) or 0)
    elapsed = float(getattr(stats, "elapsed", 0.0) or 0.0)
    analysis = analyze(state)
    min_cells, verdicts = _min_freecells(state, solve_fn=variant_solver)
    score, rationale, components = _score(
        min_cells,
        expanded,
        analysis.buried_score,
        len(getattr(main, "solution", [])),
    )
    level = level_from_score(score)
    rationale.append("Verdicts par nombre de cellules : " + ", ".join(f"{k}={v}" for k, v in verdicts.items()))
    return DifficultyReport(
        level=level,
        label=LEVEL_NAMES[level],
        score=score,
        min_freecells=min_cells,
        solution_length=len(getattr(main, "solution", [])),
        solver_expanded=expanded,
        solver_elapsed=elapsed,
        buried_score=analysis.buried_score,
        rationale=rationale,
        solution=list(getattr(main, "solution", [])),
        components=components,
        statistics={
            "solver": getattr(stats, "to_dict", lambda: {})(),
            "freecell_verdicts": verdicts,
            "analysis": analysis.to_dict(),
        },
    )


def quick_level(state: State, *, expanded: int = 0, solution_length: int = 0) -> int:
    """Estimation rapide sans tests de variantes, pour l'affichage."""
    analysis = analyze(state)
    score, _, _ = _score(4, expanded, analysis.buried_score, solution_length)
    return level_from_score(score)


__all__ = [
    "BURIED_MAX",
    "DifficultyReport",
    "LEVEL_DESCRIPTIONS",
    "LEVEL_NAMES",
    "LEVEL_THRESHOLDS",
    "assess_deal",
    "buried_component",
    "buried_percentile",
    "buried_reference",
    "compute_score",
    "level_from_score",
    "quick_level",
    "state_with_freecells",
]
