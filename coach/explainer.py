"""Étiquetage et explication en langage naturel de chaque coup.

Le solveur fournit *une* solution valide ; ce module y ajoute la couche
pédagogique : pourquoi ce coup est utile, quelle carte il libère, quelle
ressource il économise.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from coach.analyzer import analyze
from coach.texts_fr import label_text, t
from engine.cards import Card
from engine.rules import Move, apply_move, describe_move, safe_for_foundation
from engine.state import State

#: Ordre de priorité des étiquettes pour choisir l'explication principale.
LABEL_PRIORITY = (
    "FONDATION",
    "FONDATION_RISQUE",
    "LIBERE_CARTE_BASSE",
    "LIBERE_CELLULE",
    "VIDE_COLONNE",
    "PLACE_ROI",
    "CONSTRUIT_SEQUENCE",
    "SUPERMOVE",
    "EVITE_CELLULE",
    "PREPARATION",
)


@dataclass(slots=True)
class MoveExplanation:
    """Explication d'un coup de la solution."""

    index: int
    move: Move
    labels: list[str]
    title: str
    text: str
    card: str | None = None
    source_column: int | None = None
    dest_column: int | None = None
    auto: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "move": self.move.to_dict(),
            "labels": self.labels,
            "title": self.title,
            "text": self.text,
            "card": self.card,
            "source_column": self.source_column,
            "dest_column": self.dest_column,
            "auto": self.auto,
        }


def explain_move(
    before: State,
    move: Move,
    after: State,
    *,
    index: int = 0,
    next_move: Move | None = None,
    following_moves: Iterable[Move] | None = None,
    auto: bool = False,
) -> MoveExplanation:
    """Étiquette un coup et rédige son explication.

    ``following_moves`` est la suite de la solution après ce coup. Elle sert
    à donner un objectif concret aux coups de préparation. ``next_move`` reste
    accepté pour les appelants qui ne connaissent que le coup suivant.
    """
    future_moves = (
        list(following_moves)
        if following_moves is not None
        else ([next_move] if next_move is not None else [])
    )
    labels: list[str] = []
    card = _moved_bottom_card(before, move)
    source_column = move.source_index if move.source == "column" else None
    dest_column = move.dest_index if move.dest == "column" else None

    if move.dest == "foundation":
        if card is not None and safe_for_foundation(before, card):
            labels.append("FONDATION")
        else:
            labels.append("FONDATION_RISQUE")
        if auto:
            labels.append("AUTOPLAY")
    else:
        if move.count > 1:
            labels.append("SUPERMOVE")
        if move.source == "freecell" and move.dest == "column":
            labels.append("LIBERE_CELLULE")

        if move.source == "column" and source_column is not None:
            source = before.columns[source_column]
            if len(source) == move.count:
                labels.append("VIDE_COLONNE")
            elif len(source) > move.count:
                exposed = source[-move.count - 1]
                if exposed.rank <= 2:
                    labels.append("LIBERE_CARTE_BASSE")

        if move.dest == "column":
            destination = before.columns[move.dest_index]
            if not destination:
                if card is not None and card.rank == 13:
                    labels.append("PLACE_ROI")
                elif move.source == "column":
                    labels.append("PREPARATION")
            else:
                if move.count > 1 or card is not None:
                    labels.append("CONSTRUIT_SEQUENCE")

        if move.dest == "freecell" and move.source == "column" and source_column is not None:
            source = before.columns[source_column]
            if len(source) > 1 and source[-2].rank <= 2:
                labels.append("LIBERE_CARTE_BASSE")

        if move.dest == "column" and move.source == "freecell":
            labels.append("EVITE_CELLULE")

    if not labels:
        labels.append("PREPARATION")

    # Dédoublonner en conservant l'ordre de priorité.
    ordered: list[str] = []
    for label in LABEL_PRIORITY:
        if label in labels:
            ordered.append(label)
    for label in labels:
        if label not in ordered:
            ordered.append(label)

    primary = ordered[0]
    title = label_text(primary)
    text = _explanation_text(primary, before, move, after, card, future_moves)
    return MoveExplanation(
        index=index,
        move=move,
        labels=ordered,
        title=title,
        text=text,
        card=card.code if card else None,
        source_column=source_column,
        dest_column=dest_column,
        auto=auto,
    )


def explain_solution(
    state: State,
    moves: Iterable[Move],
    *,
    include_states: bool = False,
) -> list[dict[str, Any]]:
    """Explique tous les coups d'une solution, dans l'ordre."""
    current = state
    move_list = list(moves)
    steps: list[dict[str, Any]] = []
    for index, move in enumerate(move_list):
        after = apply_move(current, move)
        explanation = explain_move(
            current,
            move,
            after,
            index=index,
            following_moves=move_list[index + 1 : index + 6],
            auto=False,
        )
        step = explanation.to_dict()
        step["description"] = describe_move(current, move)
        if include_states:
            step["state_before"] = current.to_dict()
            step["state_after"] = after.to_dict()
        steps.append(step)
        current = after
    return steps


def build_hint(
    state: State,
    solution: Iterable[Move] | None,
    level: str = "medium",
    *,
    analysis: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construit un indice de niveau léger, moyen ou complet.

    Args:
        state: Position courante (déjà normalisée par l'auto-play).
        solution: Solution du solveur depuis cette position.
        level: ``light``, ``medium`` ou ``full``.
    """
    moves = list(solution) if solution else []
    if not moves:
        return {
            "level": level,
            "available": False,
            "text": t("error.solver_unavailable"),
            "labels": [],
            "move": None,
        }

    first = moves[0]
    before = state
    after = apply_move(before, first)
    explanation = explain_move(before, first, after, index=0, following_moves=moves[1:6])
    report = analyze(state)
    target_column = first.source_index if first.source == "column" else first.dest_index
    if first.dest == "foundation":
        target_column = None

    if level == "light":
        # L'indice léger ne révèle que la zone à examiner : ni étiquette,
        # ni explication du coup, ni destination.
        if first.dest == "foundation":
            text = "Regardez les fondations."
        elif first.source == "freecell":
            text = "Regardez les cellules libres."
        else:
            text = f"Regardez la colonne {target_column + 1}."
        return {
            "level": level,
            "available": True,
            "text": text,
            "labels": [],
            "analysis": analysis or report.to_dict(),
        }
    elif level == "medium":
        principle = explanation.title
        if first.source == "column":
            text = f"{explanation.title}. Appuyez-vous sur la colonne {first.source_index + 1}."
        else:
            text = f"{explanation.title}. Une cellule libre peut se libérer."
    else:
        principle = explanation.title
        text = _full_hint_text(before, first, explanation)

    return {
        "level": level,
        "available": True,
        "text": text,
        "principle": principle,
        "explanation": explanation.to_dict(),
        "move": describe_move(before, first),
        "target": {
            "source": first.source,
            "source_index": first.source_index,
            "dest": first.dest,
            "dest_index": first.dest_index,
            "count": first.count,
            "column": target_column,
        },
        "labels": explanation.labels,
        "analysis": analysis or report.to_dict(),
    }


def _full_hint_text(state: State, move: Move, explanation: MoveExplanation) -> str:
    card = _moved_bottom_card(state, move)
    if move.source == "column":
        source = f"la colonne {move.source_index + 1}"
    else:
        source = f"la cellule libre {move.source_index + 1}"
    if move.dest == "foundation":
        destination = "la fondation"
    elif move.dest == "column":
        destination = f"la colonne {move.dest_index + 1}"
    else:
        destination = f"la cellule libre {move.dest_index + 1}"
    card_text = card.symbol if card else "la carte"
    count_text = f"{move.count} cartes" if move.count > 1 else card_text
    return f"Déplacez {count_text} de {source} vers {destination}. {explanation.text}"


def _explanation_text(
    label: str,
    before: State,
    move: Move,
    after: State,
    card: Card | None,
    following_moves: list[Move],
) -> str:
    if label in ("FONDATION", "FONDATION_RISQUE"):
        return t(f"explain.{label}", card=card.symbol if card else "La carte")
    if label == "LIBERE_CARTE_BASSE":
        if card is not None and card.rank <= 2:
            if card.rank == 1:
                return t("explain.LIBERE_CARTE_BASSE_SAFE_ACE", card=card.symbol)
            ace = Card.make(1, card.suit)
            return t(
                "explain.LIBERE_CARTE_BASSE_SAFE",
                card=f"le {card.symbol}",
                ace=ace.symbol,
            )
        low = _exposed_low_card(before, move)
        if low is None:
            # Le libellé ne doit jamais décrire la carte déplacée elle-même.
            return t("explain.LIBERE_CARTE_BASSE_GENERIC")
        above = move.count
        above_phrase = ""
        if above == 1:
            above_phrase = t("explain.above_one")
        elif above > 1:
            above_phrase = t("explain.above", count=above)
        return t(
            "explain.LIBERE_CARTE_BASSE",
            low_card=low.symbol,
            above_phrase=above_phrase,
        )
    if label == "VIDE_COLONNE":
        return t("explain.VIDE_COLONNE", column=move.source_index + 1)
    if label == "LIBERE_CELLULE":
        return t("explain.LIBERE_CELLULE", card=card.symbol if card else "la carte")
    if label == "PLACE_ROI":
        return t("explain.PLACE_ROI")
    if label == "CONSTRUIT_SEQUENCE":
        sequence = _sequence_text(before, move)
        return t("explain.CONSTRUIT_SEQUENCE", sequence=sequence)
    if label == "SUPERMOVE":
        return t(
            "explain.SUPERMOVE",
            count=move.count,
            capacity=before.supermove_capacity(destination_is_empty=not before.columns[move.dest_index] if move.dest == "column" else False),
        )
    if label == "EVITE_CELLULE":
        return t("explain.EVITE_CELLULE")
    if label == "PREPARATION":
        return _preparation_goal_text(after, following_moves)
    if label == "AUTOPLAY":
        return t("explain.AUTOPLAY")
    return t("explain.DEFAULT")


GAIN_LABELS = (
    "LIBERE_CARTE_BASSE",
    "VIDE_COLONNE",
    "FONDATION",
    "LIBERE_CELLULE",
    "PLACE_ROI",
)
_PREPARATION_WINDOW = 5


def _preparation_goal_text(state: State, following_moves: list[Move]) -> str:
    """Décrit le premier gain réellement préparé dans les cinq coups suivants.

    Une préparation qui ne fait que mettre une carte en cellule n'est pas un
    objectif en soi. On parcourt donc la solution jusqu'au premier coup qui
    libère une carte basse, vide une colonne, monte en fondation, récupère une
    cellule ou place un roi.
    """
    current = state
    for offset, raw_move in enumerate(following_moves[:_PREPARATION_WINDOW]):
        move = _adapt_freecell_move(current, raw_move)
        try:
            after = apply_move(current, move)
        except Exception:
            break
        future = explain_move(current, move, after, index=offset, following_moves=[])
        for label in future.labels:
            if label in GAIN_LABELS:
                return _gain_text(current, move, label)
        current = after
    return t("explain.PREPARATION")


def _gain_text(state: State, move: Move, label: str) -> str:
    if label == "LIBERE_CARTE_BASSE":
        low = _exposed_low_card(state, move)
        if low is not None:
            return f"Prépare la libération du {low.symbol} en colonne {move.source_index + 1}."
    elif label == "VIDE_COLONNE":
        return f"Prépare la libération de la colonne {move.source_index + 1}."
    elif label == "FONDATION":
        card = _moved_bottom_card(state, move)
        return f"Prépare la montée du {card.symbol if card else 'la carte'} en fondation."
    elif label == "LIBERE_CELLULE":
        return "Prépare la récupération d'une cellule."
    elif label == "PLACE_ROI":
        card = _moved_bottom_card(state, move)
        return f"Prépare le placement du {card.symbol if card else 'Roi'} dans une colonne vide."
    return t("explain.PREPARATION")


def _adapt_freecell_move(state: State, move: Move) -> Move:
    """Adapte les indices compactés du solveur aux cellules réelles."""
    if move.source != "freecell" and move.dest != "freecell":
        return move
    occupied = [index for index, card in enumerate(state.freecells) if card is not None]
    empty = [index for index, card in enumerate(state.freecells) if card is None]
    source_index = move.source_index
    dest_index = move.dest_index
    if move.source == "freecell" and 0 <= move.source_index < len(occupied):
        source_index = occupied[move.source_index]
    if move.dest == "freecell" and empty:
        dest_index = empty[0]
    return Move(move.source, source_index, move.dest, dest_index, move.count)


def _moved_bottom_card(state: State, move: Move) -> Card | None:
    if move.source == "column":
        column = state.columns[move.source_index]
        return column[-move.count] if column and len(column) >= move.count else None
    return state.freecells[move.source_index]


def _exposed_low_card(state: State, move: Move) -> Card | None:
    if move.source != "column":
        return None
    column = state.columns[move.source_index]
    if len(column) <= move.count:
        return None
    candidate = column[-move.count - 1]
    return candidate if candidate.rank <= 2 else None


def _sequence_text(state: State, move: Move) -> str:
    if move.dest != "column":
        return ""
    destination = state.columns[move.dest_index]
    cards = list(destination[-1:]) if destination else []
    if move.source == "column":
        cards.extend(state.columns[move.source_index][-move.count:])
    elif move.source == "freecell":
        card = state.freecells[move.source_index]
        if card:
            cards.append(card)
    return "-".join(card.symbol for card in cards)


__all__ = [
    "LABEL_PRIORITY",
    "MoveExplanation",
    "build_hint",
    "explain_move",
    "explain_solution",
]
