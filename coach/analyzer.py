"""Analyse structurelle d'une position de FreeCell.

Le rapport produit ici est **factuel** : positions des cartes basses,
colonnes faciles à vider, rois enterrés, capacité de supermove, etc. C'est
cette matière première que le plan et les explications mettent en mots.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from engine.cards import ACE, KING, Card
from engine.rules import movable_sequence_lengths
from engine.state import State


@dataclass(frozen=True, slots=True)
class CardSpot:
    """Emplacement d'une carte dans la position."""

    card: Card
    location: str  # "column" | "freecell" | "foundation"
    column: int | None = None
    depth: int = 0  # nombre de cartes au-dessus
    index: int = 0  # indice de colonne ou de cellule

    def to_dict(self) -> dict[str, Any]:
        return {
            "card": self.card.code,
            "label": self.card.label_fr,
            "symbol": self.card.symbol,
            "location": self.location,
            "column": self.column,
            "column_number": (self.column + 1) if self.column is not None else None,
            "index": self.index,
            "depth": self.depth,
            "above": self.depth,
        }


@dataclass(slots=True)
class ColumnReport:
    """Synthèse d'une colonne."""

    index: int
    length: int
    top: Card | None
    sequence_length: int
    lead_sequence: tuple[Card, ...]
    out_of_sequence: int
    low_cards: list[CardSpot] = field(default_factory=list)
    king_depth: int | None = None
    empty: bool = False

    @property
    def emptyable_estimate(self) -> int:
        """Estimation du nombre de coups nécessaires pour vider la colonne."""
        if self.empty:
            return 0
        return max(1, self.length - self.sequence_length + 1)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "column_number": self.index + 1,
            "length": self.length,
            "top": self.top.code if self.top else None,
            "top_label": self.top.label_fr if self.top else None,
            "sequence_length": self.sequence_length,
            "lead_sequence": [card.code for card in self.lead_sequence],
            "out_of_sequence": self.out_of_sequence,
            "empty": self.empty,
            "emptyable_estimate": self.emptyable_estimate,
            "low_cards": [spot.to_dict() for spot in self.low_cards],
            "king_depth": self.king_depth,
        }


@dataclass(slots=True)
class AnalysisReport:
    """Rapport complet, sérialisable pour l'API et le coach."""

    low_cards: list[CardSpot]
    columns: list[ColumnReport]
    misplaced_kings: list[CardSpot]
    blocking_cards: list[CardSpot]
    buried_low: list[CardSpot]
    empty_columns: list[int]
    empty_freecells: list[int]
    freecells_used: int
    supermove: int
    foundation_total: int
    foundation_counts: tuple[int, int, int, int]
    sequence_count: int
    longest_sequence: int
    buried_score: float
    total_cards_in_play: int

    @property
    def aces(self) -> list[CardSpot]:
        return [spot for spot in self.low_cards if spot.card.rank == ACE]

    @property
    def twos(self) -> list[CardSpot]:
        return [spot for spot in self.low_cards if spot.card.rank == 2]

    @property
    def most_urgent(self) -> list[CardSpot]:
        """Cartes basses enterrées, les plus profondes d'abord."""
        return sorted(self.buried_low, key=lambda spot: (-spot.depth, spot.card.rank))

    @property
    def easiest_columns(self) -> list[ColumnReport]:
        return sorted(
            (column for column in self.columns if not column.empty),
            key=lambda column: (column.emptyable_estimate, column.length, column.out_of_sequence),
        )

    @property
    def board_pressure(self) -> float:
        """Indicateur synthétique de difficulté apparente de la position."""
        buried_weight = sum(spot.depth for spot in self.buried_low)
        blocked_weight = len(self.blocking_cards)
        return (
            buried_weight * 1.5
            + blocked_weight * 1.2
            + len(self.misplaced_kings) * 1.0
            - len(self.empty_columns) * 2.0
            - self.freecells_available * 0.5
        )

    @property
    def freecells_available(self) -> int:
        return len(self.empty_freecells)

    def to_dict(self) -> dict[str, Any]:
        return {
            "low_cards": [spot.to_dict() for spot in self.low_cards],
            "buried_low": [spot.to_dict() for spot in self.buried_low],
            "aces": [spot.to_dict() for spot in self.aces],
            "twos": [spot.to_dict() for spot in self.twos],
            "columns": [column.to_dict() for column in self.columns],
            "misplaced_kings": [spot.to_dict() for spot in self.misplaced_kings],
            "blocking_cards": [spot.to_dict() for spot in self.blocking_cards],
            "empty_columns": self.empty_columns,
            "empty_freecells": self.empty_freecells,
            "freecells_used": self.freecells_used,
            "freecells_available": self.freecells_available,
            "supermove": self.supermove,
            "foundation_total": self.foundation_total,
            "foundation_counts": list(self.foundation_counts),
            "sequence_count": self.sequence_count,
            "longest_sequence": self.longest_sequence,
            "buried_score": round(self.buried_score, 2),
            "total_cards_in_play": self.total_cards_in_play,
            "board_pressure": round(self.board_pressure, 2),
        }


def analyze(state: State) -> AnalysisReport:
    """Analyse une position et renvoie un rapport structuré."""
    low_cards: list[CardSpot] = []
    columns: list[ColumnReport] = []
    misplaced_kings: list[CardSpot] = []
    blocking: list[CardSpot] = []
    buried_low: list[CardSpot] = []
    sequence_count = 0
    longest_sequence = 0

    for column_index, column in enumerate(state.columns):
        column_low: list[CardSpot] = []
        king_depth: int | None = None
        sequence_length = movable_sequence_lengths(state, column_index)
        sequence_count += 1 if sequence_length > 1 else 0
        longest_sequence = max(longest_sequence, sequence_length)

        for index, card in enumerate(column):
            depth = len(column) - index - 1
            if card.rank in (ACE, 2):
                spot = CardSpot(card=card, location="column", column=column_index, depth=depth, index=index)
                low_cards.append(spot)
                column_low.append(spot)
                if depth > 0:
                    buried_low.append(spot)
            if card.rank == KING:
                king_depth = depth
                if depth > 0:
                    misplaced_kings.append(
                        CardSpot(card=card, location="column", column=column_index, depth=depth, index=index)
                    )
            if index + 1 < len(column):
                above = column[index + 1]
                same_color = above.is_red == card.is_red
                # Une « carte bloquante » est une carte haute (10+) posée
                # directement sur une carte basse (5 ou moins) de même couleur.
                if same_color and above.rank >= 10 and card.rank <= 5:
                    blocking.append(
                        CardSpot(card=above, location="column", column=column_index, depth=depth - 1, index=index + 1)
                    )

        columns.append(
            ColumnReport(
                index=column_index,
                length=len(column),
                top=column[-1] if column else None,
                sequence_length=sequence_length,
                lead_sequence=tuple(column[-sequence_length:]) if sequence_length else (),
                out_of_sequence=max(0, len(column) - sequence_length),
                low_cards=column_low,
                king_depth=king_depth,
                empty=not column,
            )
        )

    for cell_index, card in enumerate(state.freecells):
        if card is None:
            continue
        if card.rank in (ACE, 2):
            low_cards.append(CardSpot(card=card, location="freecell", depth=0, index=cell_index))
        if card.rank == KING:
            misplaced_kings.append(CardSpot(card=card, location="freecell", depth=0, index=cell_index))

    # Cartes déjà aux fondations, utiles pour l'affichage du rapport.
    for suit, count in enumerate(state.foundations):
        for rank in range(1, count + 1):
            if rank in (ACE, 2):
                low_cards.append(
                    CardSpot(card=Card.make(rank, suit), location="foundation", depth=0, index=suit)
                )

    buried_score = sum(spot.depth for spot in buried_low)
    return AnalysisReport(
        low_cards=low_cards,
        columns=columns,
        misplaced_kings=misplaced_kings,
        blocking_cards=blocking,
        buried_low=buried_low,
        empty_columns=list(state.empty_columns),
        empty_freecells=list(state.empty_freecells),
        freecells_used=sum(1 for card in state.freecells if card is not None),
        supermove=state.supermove_capacity(),
        foundation_total=state.foundation_total,
        foundation_counts=state.foundations,
        sequence_count=sequence_count,
        longest_sequence=longest_sequence,
        buried_score=buried_score,
        total_cards_in_play=52 - state.foundation_total,
    )


def describe_column(report: ColumnReport) -> str:
    """Description courte d'une colonne (utile aux tests et journaux)."""
    if report.empty:
        return f"colonne {report.index + 1} vide"
    top = report.top.code if report.top else "?"
    return f"colonne {report.index + 1} : {report.length} cartes, sommet {top}"


__all__ = [
    "AnalysisReport",
    "CardSpot",
    "ColumnReport",
    "analyze",
    "describe_column",
]
