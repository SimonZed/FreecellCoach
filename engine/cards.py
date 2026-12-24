"""Cards, suits and ranks.

A card is represented by a compact integer from 0 to 51:

    code = (rank - 1) * 4 + suit

with rank from 1 (Ace) to 13 (King) and suit from 0 to 3 in the order
♣ (clubs), ♦ (diamonds), ♥ (hearts), ♠ (spades).

``Card`` is an ``int`` subclass: it compares and hashes as fast as an integer
while exposing ``rank``, ``suit``, ``color`` and a readable notation
("TH" = 10♥). This trade-off matters for the solver, which handles hundreds
of thousands of states.

The ace of clubs has code 0. ``Card`` is nevertheless always truthy, so that
``if card`` only distinguishes a card from an empty slot (None).
"""

from __future__ import annotations

from typing import Iterable

RANKS = "A23456789TJQK"
SUITS = "CDHS"
SUIT_SYMBOLS = "♣♦♥♠"
SUIT_NAMES = {
    0: "clubs",
    1: "diamonds",
    2: "hearts",
    3: "spades",
}
SUIT_NAMES_PLURAL = {
    0: "clubs",
    1: "diamonds",
    2: "hearts",
    3: "spades",
}

CLUBS = 0
DIAMONDS = 1
HEARTS = 2
SPADES = 3
RED_SUITS = frozenset((DIAMONDS, HEARTS))
BLACK_SUITS = frozenset((CLUBS, SPADES))

ACE = 1
KING = 13

#: Ranks whose foundation move is always considered safe.
ALWAYS_SAFE_RANKS = frozenset((ACE, 2))


class Card(int):
    """A card from a 52-card deck, encoded as an integer from 0 to 51."""

    __slots__ = ()

    def __new__(cls, code: int) -> "Card":
        if not 0 <= int(code) < 52:
            raise ValueError(f"Invalid card code: {code!r}")
        return int.__new__(cls, int(code))

    def __bool__(self) -> bool:
        """Always true: the ace of clubs (code 0) is a card, not an empty slot."""
        return True

    @classmethod
    def make(cls, rank: int, suit: int) -> "Card":
        """Build a card from a rank (1..13) and a suit (0..3)."""
        if not 1 <= rank <= 13:
            raise ValueError(f"Invalid rank: {rank!r}")
        if not 0 <= suit <= 3:
            raise ValueError(f"Invalid suit: {suit!r}")
        return cls((rank - 1) * 4 + suit)

    @classmethod
    def parse(cls, text: str) -> "Card":
        """Parse a notation such as ``AC``, ``TH``, ``10D`` or ``J♠``."""
        value = text.strip().upper()
        if not value:
            raise ValueError("Empty card")
        # Optional Unicode symbols.
        value = value.replace("♣", "C").replace("♦", "D").replace("♥", "H").replace("♠", "S")
        suit_char = value[-1]
        rank_text = value[:-1]
        if rank_text == "10":
            rank_text = "T"
        if suit_char not in SUITS or len(rank_text) != 1:
            raise ValueError(f"Invalid card notation: {text!r}")
        try:
            rank = RANKS.index(rank_text) + 1
        except ValueError as exc:
            raise ValueError(f"Invalid rank: {text!r}") from exc
        return cls.make(rank, SUITS.index(suit_char))

    @property
    def rank(self) -> int:
        """Rank, from 1 (Ace) to 13 (King)."""
        return int(self) // 4 + 1

    @property
    def suit(self) -> int:
        """Suit, from 0 (♣) to 3 (♠)."""
        return int(self) % 4

    @property
    def color(self) -> str:
        """``"red"`` or ``"black"``."""
        return "red" if self.suit in RED_SUITS else "black"

    @property
    def is_red(self) -> bool:
        """True for a diamond or a heart."""
        return self.suit in RED_SUITS

    @property
    def code(self) -> str:
        """Short notation, for example ``JD`` or ``TH``."""
        return f"{RANKS[self.rank - 1]}{SUITS[self.suit]}"

    @property
    def label(self) -> str:
        """Display label, for example "Jack of diamonds"."""
        names = {
            1: "Ace",
            11: "Jack",
            12: "Queen",
            13: "King",
        }
        rank = names.get(self.rank, str(self.rank))
        suit = SUIT_NAMES[self.suit]
        return f"{rank} of {suit}"

    @property
    def symbol(self) -> str:
        """Rank followed by the suit symbol, for example ``10♥``."""
        return f"{_rank_label(self.rank)}{SUIT_SYMBOLS[self.suit]}"

    def __repr__(self) -> str:
        return self.code

    def __str__(self) -> str:
        return self.code


def _rank_label(rank: int) -> str:
    if rank == 1:
        return "A"
    if rank == 10:
        return "10"
    if rank == 11:
        return "J"
    if rank == 12:
        return "Q"
    if rank == 13:
        return "K"
    return str(rank)


def card_from_code(code: int) -> Card:
    """Convert an integer 0..51 into a ``Card`` (solver shortcut)."""
    return Card(code)


def make_deck() -> list[Card]:
    """Return the ordered deck: AC, AD, AH, AS, 2C, … KS."""
    return [Card(i) for i in range(52)]


def parse_cards(text: str) -> list[Card]:
    """Parse a series of cards separated by spaces or commas."""
    cleaned = text.replace(",", " ")
    return [Card.parse(part) for part in cleaned.split()]


def sort_cards(cards: Iterable[Card]) -> tuple[Card, ...]:
    """Sort by rank then suit (useful for stable display)."""
    return tuple(sorted(cards, key=lambda card: (card.rank, card.suit)))
