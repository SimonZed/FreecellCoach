"""Deal generation: Microsoft algorithm and random deals.

The Microsoft algorithm is the one documented on Rosetta Code ("Deal cards
for FreeCell") and reproduced by Freecell Solver. Deal #1 is used as a test
vector in the unit tests; deal #11982 is known to be unsolvable and is refused
by the application.
"""

from __future__ import annotations

import random
import secrets
from dataclasses import dataclass
from typing import Literal

from .cards import Card, make_deck
from .state import State

DealSource = Literal["ms", "random"]

#: Microsoft deals known to be unsolvable (at least those from the project brief).
KNOWN_UNSOLVABLE_MS: frozenset[int] = frozenset({11982})

MS_MIN = 1
MS_MAX = 1_000_000

#: Official test vector for Microsoft deal #1, in deal order
#: (the first line corresponds to the bottom of the columns).
MS_DEAL_1_ROWS = (
    "JD 2D 9H JC 5D 7H 7C 5H",
    "KD KC 9S 5S AD QC KH 3H",
    "2S KS 9D QD JS AS AH 3C",
    "4C 5C TS QH 4H AC 4D 7S",
    "3S TD 4S TH 8H 2C JH 7D",
    "6D 8S 8D QS 6C 3D 8C TC",
    "6S 9C 2H 6H",
)


def ms_deal_order(seed: int) -> list[Card]:
    """Return the 52 cards of Microsoft deal ``seed`` in deal order.

    Deal order runs from the bottom to the top of the columns: the first card
    goes to the bottom of column 1, the next to the bottom of column 2, etc.
    """
    if not isinstance(seed, int) or seed < 0:
        raise ValueError("The deal number must be a positive integer")
    deck = make_deck()
    state = seed & 0x7FFFFFFF
    dealt: list[Card] = []
    for remaining in range(51, -1, -1):
        state = (state * 214013 + 2531011) & 0x7FFFFFFF
        rand = state >> 16
        index = rand % (remaining + 1)
        deck[remaining], deck[index] = deck[index], deck[remaining]
        dealt.append(deck[remaining])
    return dealt


def ms_deal_rows(seed: int) -> list[str]:
    """Representation as rows of 8 cards, to verify the test vector."""
    cards = ms_deal_order(seed)
    return [" ".join(card.code for card in cards[start : start + 8]) for start in range(0, 52, 8)]


def random_deal_order(seed: int | None = None) -> tuple[list[Card], int]:
    """Standard shuffle with a reproducible 64-bit seed.

    Returns:
        (deal order, seed used)
    """
    if seed is None:
        seed = secrets.randbits(64)
    rng = random.Random(seed)
    deck = make_deck()
    rng.shuffle(deck)
    return deck, seed


@dataclass(frozen=True, slots=True)
class Deal:
    """A deal ready to play."""

    source: DealSource
    order: tuple[Card, ...]
    number: int | None = None
    seed: str | None = None
    freecells_count: int = 4

    def __post_init__(self) -> None:
        if len(self.order) != 52 or len(set(self.order)) != 52:
            raise ValueError("A deal must contain the 52 cards, without duplicates")

    @classmethod
    def from_ms(cls, number: int, freecells_count: int = 4) -> "Deal":
        """Numbered Microsoft deal from 1 to 1,000,000."""
        if not MS_MIN <= number <= MS_MAX:
            raise ValueError(f"The number must be between {MS_MIN} and {MS_MAX}")
        return cls(
            source="ms",
            order=tuple(ms_deal_order(number)),
            number=number,
            freecells_count=freecells_count,
        )

    @classmethod
    def from_random(cls, seed: int | None = None, freecells_count: int = 4) -> "Deal":
        """Reproducible random deal from a 64-bit seed."""
        order, used_seed = random_deal_order(seed)
        return cls(
            source="random",
            order=tuple(order),
            seed=str(used_seed),
            freecells_count=freecells_count,
        )

    @property
    def is_known_unsolvable(self) -> bool:
        """True if the deal is part of the known blacklist."""
        return self.source == "ms" and self.number in KNOWN_UNSOLVABLE_MS

    @property
    def identifier(self) -> str:
        """Readable identifier: ``MS 123`` or ``RANDOM 456...``."""
        if self.source == "ms":
            return f"MS {self.number}"
        return f"RANDOM {self.seed}"

    @property
    def label(self) -> str:
        """Identifier displayed in the interface."""
        return f"Microsoft deal #{self.number}" if self.source == "ms" else f"Random deal (seed {self.seed})"

    def initial_state(self, freecells_count: int | None = None) -> State:
        """Corresponding initial state, optionally with fewer cells."""
        count = self.freecells_count if freecells_count is None else freecells_count
        return State.from_deal(self.order, freecells_count=count)

    def to_dict(self) -> dict[str, object]:
        """JSON metadata (without the state)."""
        return {
            "source": self.source,
            "number": self.number,
            "seed": self.seed,
            "label": self.label,
            "freecells_count": self.freecells_count,
            "known_unsolvable": self.is_known_unsolvable,
        }


def deal_from_state(
    state: State,
    *,
    source: DealSource = "random",
    number: int | None = None,
    seed: str | None = None,
) -> Deal:
    """Rebuild a deal from an initial state (import / tests)."""
    order: list[Card] = []
    for index in range(7):
        for column_index in range(8):
            column = state.columns[column_index]
            if index < len(column):
                order.append(column[index])
    return Deal(
        source=source,
        order=tuple(order),
        number=number,
        seed=seed,
        freecells_count=state.freecell_capacity,
    )


__all__ = [
    "Deal",
    "DealSource",
    "KNOWN_UNSOLVABLE_MS",
    "MS_DEAL_1_ROWS",
    "MS_MAX",
    "MS_MIN",
    "deal_from_state",
    "ms_deal_order",
    "ms_deal_rows",
    "random_deal_order",
]
