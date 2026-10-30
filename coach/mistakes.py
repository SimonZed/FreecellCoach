"""Détection d'erreurs et du point de non-retour.

Les alertes sont volontairement graduées : un simple avertissement ne doit
pas casser le plaisir de jouer. Le seul message bloquant est celui du
point de non-retour, lorsqu'il est **prouvé** par le solveur.
"""

from __future__ import annotations

from typing import Any, Literal

from coach.texts_fr import t
from engine.cards import Card
from engine.rules import Move, can_stack, is_reverse, safe_for_foundation
from engine.state import State
from solver.solver import SolveResult

SolvabilityVerdict = Literal["solvable", "unsolvable_proven", "unknown_timeout"]


def solvability_verdict(result: SolveResult) -> SolvabilityVerdict:
    """Expose le verdict public en trois états.

    Cette fonction est le point d'entrée unique pour les alertes : seul
    ``unsolvable_proven`` autorise le message « point de non-retour ».
    """
    return result.verdict


def same_move(state: State, first: Move, second: Move) -> bool:
    """Compare deux coups, en tenant compte des cellules libres interchangeables.

    Les indices de cellules vides n'ont pas de signification : deux cartes
    placées dans deux cellules vides différentes représentent le même coup.
    Pour une carte déjà en cellule, on compare son identité plutôt que son
    indice, qui peut avoir été compacté par le solveur.
    """
    if first.source != second.source or first.dest != second.dest or first.count != second.count:
        return False
    if first.source == "column":
        if first.source_index != second.source_index:
            return False
    else:
        if state.freecells[first.source_index] != state.freecells[second.source_index]:
            return False
    if first.dest == "freecell":
        return True
    return first.dest_index == second.dest_index


def detect_mistakes(
    before: State,
    move: Move,
    after: State,
    *,
    previous_move: Move | None = None,
    expected_move: Move | None = None,
    no_net: bool = False,
) -> list[dict[str, Any]]:
    """Analyse un coup du joueur et renvoie les alertes pédagogiques.

    ``expected_move`` est le premier coup de la solution courante du solveur
    (celui que propose l'indice complet). S'il est fourni et que le joueur joue
    exactement ce coup, aucune erreur pédagogique n'est comptée : suivre la
    solution n'est jamais une faute.
    """
    if no_net:
        return []
    if expected_move is not None and same_move(before, move, expected_move):
        return []
    alerts: list[dict[str, Any]] = []

    if previous_move is not None and is_reverse(previous_move, move):
        alerts.append(
            _alert(
                "WASTED_REVERSE",
                "warning",
                t("mistake.WASTED_REVERSE.title"),
                t("mistake.WASTED_REVERSE"),
            )
        )

    if move.dest == "freecell":
        if _freecell_was_avoidable(before, move) and not _exposes_low_card(before, move):
            alerts.append(
                _alert(
                    "WASTED_FREECELL",
                    "info",
                    t("mistake.WASTED_FREECELL.title"),
                    t("mistake.WASTED_FREECELL"),
                )
            )

    if move.dest == "foundation":
        card = _moved_card(before, move)
        if card is not None and not safe_for_foundation(before, card):
            alerts.append(
                _alert(
                    "UNSAFE_FOUNDATION",
                    "info",
                    t("mistake.UNSAFE_FOUNDATION.title"),
                    t("mistake.UNSAFE_FOUNDATION"),
                )
            )

    foundation_gain = after.foundation_total - before.foundation_total
    resources_before = len(before.empty_freecells) + len(before.empty_columns)
    resources_after = len(after.empty_freecells) + len(after.empty_columns)
    if (
        resources_after < resources_before
        and foundation_gain == 0
        and not _exposes_low_card(before, move)
        and after.empty_columns == before.empty_columns
    ):
        alerts.append(
            _alert(
                "CELL_COST",
                "info",
                t("mistake.CELL_COST.title"),
                t("mistake.CELL_COST"),
            )
        )

    return alerts


def solvability_alert(result: SolveResult, *, no_net: bool = False) -> dict[str, Any] | None:
    """Transforme un verdict du solveur en alerte pédagogique.

    Seul ``unsolvable_proven`` déclenche le bandeau bloquant « point de
    non-retour ». Un délai dépassé reste une ``Analyse incertaine`` discrète :
    c'est une information, pas une condamnation.
    """
    if no_net:
        return None
    verdict = solvability_verdict(result)
    if verdict == "solvable":
        return None
    if verdict == "unsolvable_proven":
        return {
            "type": "POINT_OF_NO_RETURN",
            "severity": "danger",
            "title": t("mistake.POINT_OF_NO_RETURN.title"),
            "text": t("mistake.POINT_OF_NO_RETURN"),
            "final": True,
            "discrete": False,
        }
    return {
        "type": "ANALYSE_INCERTAINE",
        "severity": "info",
        "title": t("mistake.UNKNOWN.title"),
        "text": t("mistake.UNKNOWN"),
        "final": False,
        "discrete": True,
    }


def _alert(type_: str, severity: str, title: str, text: str) -> dict[str, Any]:
    return {"type": type_, "severity": severity, "title": title, "text": text, "final": False}


def _moved_card(state: State, move: Move) -> Card | None:
    if move.source == "column":
        column = state.columns[move.source_index]
        return column[-move.count] if column and len(column) >= move.count else None
    return state.freecells[move.source_index]


def _exposes_low_card(state: State, move: Move) -> bool:
    if move.source != "column":
        return False
    column = state.columns[move.source_index]
    if len(column) <= move.count:
        return False
    return column[-move.count - 1].rank <= 2


def _freecell_was_avoidable(state: State, move: Move) -> bool:
    """La carte mise en cellule pouvait-elle aller sur une colonne ?"""
    card = _moved_card(state, move)
    if card is None:
        return False
    for dest_index, destination in enumerate(state.columns):
        if not destination:
            continue
        if dest_index == move.source_index and move.source == "column":
            continue
        if can_stack(card, destination[-1]):
            return True
    return False


def detect_point_of_no_return(
    result: SolveResult,
    *,
    before_state: State | None = None,
) -> dict[str, Any] | None:
    """Alias sémantique de ``solvability_alert`` pour le service de jeu."""
    alert = solvability_alert(result)
    if alert is None:
        return None
    if before_state is not None:
        alert["last_safe"] = before_state.position_code()
    return alert


__all__ = [
    "SolvabilityVerdict",
    "detect_mistakes",
    "detect_point_of_no_return",
    "same_move",
    "solvability_alert",
    "solvability_verdict",
]
