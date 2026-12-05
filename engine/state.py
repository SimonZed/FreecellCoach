"""Immutable state of a FreeCell game.

Columns are stored **bottom to top**. The four foundations are represented by
the number of cards already placed for each suit (from 0 to 13): a foundation
is always ordered, so the counter is enough.

The canonical hash ignores the order of columns and free cells. Two positions
that differ only by a permutation are therefore the same state for the solver,
which greatly reduces the search space.
"""

from __future__ import annotations

import base64
import json
import zlib
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from .cards import ACE, KING, Card, make_deck, parse_cards

COLUMN_COUNT = 8
DEFAULT_FREECELLS = 4


@dataclass(frozen=True, slots=True)
class State:
    """Complete, immutable position of a game.

    Attributes:
        columns: Eight columns, each from bottom to top.
        freecells: Free cells (0 to 4), with empty slots set to None.
        foundations: Number of foundation cards for ♣, ♦, ♥, ♠.
    """

    columns: tuple[tuple[Card, ...], ...]
    freecells: tuple[Card | None, ...] = (None, None, None, None)
    foundations: tuple[int, int, int, int] = (0, 0, 0, 0)

    def __post_init__(self) -> None:
        if len(self.columns) != COLUMN_COUNT:
            raise ValueError(f"A FreeCell state must have {COLUMN_COUNT} columns")
        if not 0 <= len(self.freecells) <= DEFAULT_FREECELLS:
            raise ValueError("The number of free cells must be between 0 and 4")
        if len(self.foundations) != 4:
            raise ValueError("There must be four foundations")
        for count in self.foundations:
            if not 0 <= count <= 13:
                raise ValueError("Invalid foundation counter")
        # All cards outside the foundations must be distinct.
        cards_seen: set[int] = set()
        for column in self.columns:
            for card in column:
                if int(card) in cards_seen:
                    raise ValueError(f"Duplicate card: {card}")
                cards_seen.add(int(card))
        for card in self.freecells:
            if card is not None:
                if int(card) in cards_seen:
                    raise ValueError(f"Duplicate card: {card}")
                cards_seen.add(int(card))
        for suit, count in enumerate(self.foundations):
            for rank in range(1, count + 1):
                code = (rank - 1) * 4 + suit
                if code in cards_seen:
                    raise ValueError(f"Card both in a foundation and on the board: {Card(code)}")

    # ------------------------------------------------------------------
    # Constructors
    # ------------------------------------------------------------------
    @classmethod
    def from_deal(cls, deal_order: Sequence[Card], freecells_count: int = 4) -> "State":
        """Build the initial state from the 52 cards in deal order.

        The first card dealt to a column is its bottom card; the following
        cards are stacked on top, as in a real deal.
        """
        if len(deal_order) != 52:
            raise ValueError("A deal must contain exactly 52 cards")
        if len(set(deal_order)) != 52:
            raise ValueError("A deal must not contain duplicates")
        columns: list[list[Card]] = [[] for _ in range(COLUMN_COUNT)]
        for index, card in enumerate(deal_order):
            columns[index % COLUMN_COUNT].append(card)
        if not 0 <= freecells_count <= 4:
            raise ValueError("The number of free cells must be between 0 and 4")
        return cls(
            columns=tuple(tuple(column) for column in columns),
            freecells=(None,) * freecells_count,
            foundations=(0, 0, 0, 0),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "State":
        """Rebuild a state from its JSON form (see ``to_dict``)."""
        columns = tuple(tuple(Card.parse(card) for card in column) for column in data["columns"])
        freecells = tuple(Card.parse(cell) if cell else None for cell in data["freecells"])
        foundations_data = data.get("foundations", [0, 0, 0, 0])
        if isinstance(foundations_data, dict):
            foundations = tuple(int(foundations_data[suit]) for suit in "CDHS")
        else:
            foundations = tuple(int(value) for value in foundations_data)
        return cls(columns=columns, freecells=freecells, foundations=foundations)  # type: ignore[arg-type]

    @classmethod
    def from_text(cls, text: str) -> "State":
        """Import a state exported by ``to_text``."""
        return cls.from_dict(json.loads(text))

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------
    @property
    def freecell_capacity(self) -> int:
        """Number of free cells in this variant (0 to 4)."""
        return len(self.freecells)

    @property
    def empty_freecells(self) -> tuple[int, ...]:
        """Indices of empty free cells."""
        return tuple(index for index, card in enumerate(self.freecells) if card is None)

    @property
    def empty_columns(self) -> tuple[int, ...]:
        """Indices of empty columns."""
        return tuple(index for index, column in enumerate(self.columns) if not column)

    @property
    def foundation_total(self) -> int:
        """Total number of cards already moved to the foundations."""
        return sum(self.foundations)

    @property
    def is_won(self) -> bool:
        """True if all 52 cards are on the foundations."""
        return self.foundation_total == 52

    def top(self, column_index: int) -> Card | None:
        """Top card of a column, or None if the column is empty."""
        column = self.columns[column_index]
        return column[-1] if column else None

    def foundation_top(self, suit: int) -> Card | None:
        """Last card placed on a foundation, or None."""
        count = self.foundations[suit]
        return Card((count - 1) * 4 + suit) if count else None

    def compact_freecells(self) -> "State":
        """Compact cards in free cells into the first slots.

        Cells are interchangeable; this normalization ensures indices returned
        by a solver remain valid in the session.
        """
        cards = [card for card in self.freecells if card is not None]
        if len(cards) == len(self.freecells) and all(
            self.freecells[index] is not None for index in range(len(cards))
        ):
            return self
        freecells = tuple(cards + [None] * (len(self.freecells) - len(cards)))
        return State(
            columns=self.columns,
            freecells=freecells,  # type: ignore[arg-type]
            foundations=self.foundations,
        )

    def supermove_capacity(self, destination_is_empty: bool = False) -> int:
        """Maximum number of cards movable in a single supermove.

        Standard formula: ``(1 + empty cells) × 2^(empty columns)``.
        If the destination is an empty column, it is excluded from the count.
        """
        free = len(self.empty_freecells)
        empty_columns = len(self.empty_columns)
        if destination_is_empty:
            empty_columns = max(0, empty_columns - 1)
        return (1 + free) * (1 << empty_columns)

    # ------------------------------------------------------------------
    # Comparison / serialization
    # ------------------------------------------------------------------
    def canonical_key(self) -> bytes:
        """Key independent of column and free-cell order."""
        column_blobs = sorted(
            bytes((len(column),)) + bytes(int(card) for card in column)
            for column in self.columns
        )
        freecells = bytes(
            sorted(52 if card is None else int(card) for card in self.freecells)
        )
        return (
            bytes(self.foundations)
            + b"|Z"
            + freecells
            + b"|C"
            + b"".join(column_blobs)
        )

    def canonical_hash(self) -> str:
        """Stable hexadecimal hash of the canonical position (sharing / tests)."""
        return zlib.crc32(self.canonical_key()).to_bytes(4, "big").hex()

    def to_dict(self) -> dict[str, Any]:
        """JSON representation for the frontend and the database."""
        return {
            "columns": [[card.code for card in column] for column in self.columns],
            "freecells": [card.code if card else None for card in self.freecells],
            "foundations": list(self.foundations),
            "foundation_top": [
                card.code if (card := self.foundation_top(suit)) else None
                for suit in range(4)
            ],
            "won": self.is_won,
            "empty_freecells": list(self.empty_freecells),
            "empty_columns": list(self.empty_columns),
            "supermove": self.supermove_capacity(),
        }

    def to_text(self) -> str:
        """Compact shareable export of a position (single-line JSON)."""
        return json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":"))

    def position_code(self) -> str:
        """Short URL-safe code representing the complete position."""
        raw = zlib.compress(self.to_text().encode("utf-8"), 9)
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    @classmethod
    def from_position_code(cls, code: str) -> "State":
        """Decode a position produced by ``position_code``."""
        padding = "=" * (-len(code) % 4)
        raw = zlib.decompress(base64.urlsafe_b64decode(code + padding))
        return cls.from_text(raw.decode("utf-8"))

    def __str__(self) -> str:
        return self.to_text()


def initial_state(freecells_count: int = 4) -> State:
    """Position of a fresh game before any deal (empty, useful for tests)."""
    return State(
        columns=tuple(() for _ in range(COLUMN_COUNT)),
        freecells=(None,) * freecells_count,
        foundations=(0, 0, 0, 0),
    )


def state_from_columns(
    columns: Sequence[Iterable[str | Card]],
    freecells: Sequence[str | Card | None] = (None, None, None, None),
    foundations: Sequence[int] = (0, 0, 0, 0),
) -> State:
    """Build a state by hand (tests, exercises, teaching positions)."""
    parsed_columns = tuple(
        tuple(card if isinstance(card, Card) else Card.parse(card) for card in column)
        for column in columns
    )
    parsed_freecells = tuple(
        cell if cell is None or isinstance(cell, Card) else Card.parse(cell) for cell in freecells
    )
    return State(
        columns=parsed_columns,
        freecells=parsed_freecells,  # type: ignore[arg-type]
        foundations=tuple(foundations),  # type: ignore[arg-type]
    )


def make_initial_deal(deal_order: Sequence[Card], freecells_count: int = 4) -> State:
    """Readable alias of ``State.from_deal``."""
    return State.from_deal(deal_order, freecells_count)


__all__ = [
    "ACE",
    "COLUMN_COUNT",
    "DEFAULT_FREECELLS",
    "KING",
    "State",
    "initial_state",
    "make_deck",
    "make_initial_deal",
    "parse_cards",
    "state_from_columns",
]
