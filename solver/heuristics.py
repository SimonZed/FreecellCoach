"""Fonctions d'évaluation et ordonnancement des coups du solveur."""

from __future__ import annotations

from engine.cards import ACE, KING
from engine.rules import Move, apply_move, auto_play_safe, legal_moves
from engine.state import State

#: Poids par défaut de l'évaluation d'un état.
DEFAULT_WEIGHTS = {
    "remaining": 1.0,
    "buried_low": 1.6,
    "buried_any": 0.08,
    "freecell": 1.4,
    "empty_freecell": -0.35,
    "empty_column": -4.0,
    "sequence": -0.35,
    "king_buried": 0.7,
    "foundation": -8.0,
}


def state_score(state: State, weights: dict[str, float] | None = None) -> float:
    """Heuristique : plus le score est bas, plus la position semble proche du but.

    La valeur n'est pas une borne inférieure exacte : elle sert à ordonner les
    coups d'une recherche pondérée, pas à garantir l'optimalité.
    """
    weights = weights or DEFAULT_WEIGHTS
    score = 0.0
    score += weights["remaining"] * (52 - state.foundation_total)
    score += weights["foundation"] * state.foundation_total

    for column in state.columns:
        for depth, card in enumerate(reversed(column)):
            if card.rank <= 2:
                score += weights["buried_low"] * depth
            elif depth:
                score += weights["buried_any"] * depth
        if column:
            # Roi enterré : il ne pourra pas être déplacé facilement.
            for index, card in enumerate(column):
                if card.rank == KING and index < len(column) - 1:
                    score += weights["king_buried"] * (len(column) - index - 1)
            # Séquences valides au sommet : bonus.
            length = 1
            best = 1
            for index in range(1, len(column)):
                if (
                    column[-index - 1].rank == column[-index].rank + 1
                    and column[-index - 1].is_red != column[-index].is_red
                ):
                    length += 1
                    best = max(best, length)
                else:
                    length = 1
            score += weights["sequence"] * best

    used_freecells = sum(1 for card in state.freecells if card is not None)
    score += weights["freecell"] * used_freecells
    score += weights["empty_freecell"] * (state.freecell_capacity - used_freecells)
    score += weights["empty_column"] * len(state.empty_columns)
    return score


def move_priority(state: State, move: Move, child: State, foundation_gain: int) -> float:
    """Score d'ordonnancement d'un coup (plus grand = essayé en premier)."""
    score = 0.0
    score += 100.0 * foundation_gain

    if move.source == "column":
        source = state.columns[move.source_index]
        remaining = len(source) - move.count
        if remaining == 0:
            score += 55.0
        else:
            below = source[-move.count - 1]
            if below.rank in (ACE, 2):
                score += 70.0
            elif below.rank <= 4:
                score += 20.0
    elif move.source == "freecell" and move.dest == "column":
        score += 30.0  # libère une cellule

    if move.dest == "freecell":
        score -= 35.0
        if move.source == "column" and state.columns[move.source_index]:
            top = state.columns[move.source_index][-1]
            if top.rank in (ACE, 2):
                score += 50.0
    elif move.dest == "column":
        destination = state.columns[move.dest_index]
        if not destination:
            card = _moved_bottom_card(state, move)
            if card is not None and card.rank == KING:
                score += 38.0
            else:
                score -= 18.0
        else:
            score += 12.0
        if move.count > 1:
            score -= 3.0 * (move.count - 1)

    # Favoriser les coups qui augmentent le nombre de colonnes vides.
    empty_before = len(state.empty_columns)
    empty_after = len(child.empty_columns)
    score += 25.0 * (empty_after - empty_before)

    # Favoriser les cartes basses exposées.
    score += 2.0 * state.foundation_total
    return score


def _moved_bottom_card(state: State, move: Move):
    if move.source == "column":
        column = state.columns[move.source_index]
        return column[-move.count] if column and move.count <= len(column) else None
    if move.source == "freecell":
        return state.freecells[move.source_index]
    return None


def ordered_children(
    state: State,
    *,
    safe_foundation_only: bool = True,
) -> list[tuple[float, Move, State, tuple[Move, ...]]]:
    """Génère et ordonne les successeurs d'un état.

    Returns:
        Liste de tuples (priorité, coup principal, état enfant normalisé,
        segment de coups incluant l'auto-play).
    """
    candidates: list[tuple[float, Move, State, tuple[Move, ...]]] = []
    for move in legal_moves(
        state,
        include_foundations=not safe_foundation_only,
        collapse_empty=True,
    ):
        child = apply_move(state, move)
        auto_moves: list[Move] = []
        if safe_foundation_only:
            child, auto_moves = auto_play_safe(child)
        elif auto_play_enabled_for_fallback(child):
            # Le fallback manuel n'auto-play pas : l'état final reste légal
            # et le solveur choisit lui-même les montées en fondation.
            pass
        gain = child.foundation_total - state.foundation_total
        # Une montée en fondation manuelle (fallback) est un segment d'un coup.
        priority = move_priority(state, move, child, gain)
        candidates.append((priority, move, child, (move, *auto_moves)))
    candidates.sort(key=lambda item: (-item[0], _move_sort_key(item[1])))
    return candidates


def auto_play_enabled_for_fallback(_state: State) -> bool:
    """Point d'extension : le fallback manuel n'active pas l'auto-play."""
    return False


def _move_sort_key(move: Move) -> tuple[int, int, int, int, int]:
    return (
        0 if move.dest == "foundation" else 1 if move.dest == "column" else 2,
        move.source_index,
        move.dest_index,
        -move.count,
        0,
    )


def heuristic_after_auto(state: State) -> float:
    """Heuristique simplifiée utilisée par la recherche best-first."""
    return state_score(state)


def lower_bound(state: State) -> float:
    """Estimation optimiste du nombre de coups restants (bornée)."""
    # Chaque carte hors fondation doit au moins être déplacée une fois.
    return float(52 - state.foundation_total)


__all__ = [
    "DEFAULT_WEIGHTS",
    "heuristic_after_auto",
    "lower_bound",
    "move_priority",
    "ordered_children",
    "state_score",
]
