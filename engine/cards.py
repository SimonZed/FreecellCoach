"""Cartes, couleurs et rangs.

Une carte est représentée par un entier compact de 0 à 51 :

    code = (rang - 1) * 4 + couleur

avec rang de 1 (As) à 13 (Roi) et couleur de 0 à 3 dans l'ordre
♣ (trèfle), ♦ (carreau), ♥ (cœur), ♠ (pique).

``Card`` est une sous-classe de ``int`` : elle se compare et se hache aussi
vite qu'un entier, tout en exposant ``rank``, ``suit``, ``color`` et une
notation lisible (« TH » = 10♥). Ce compromis est important pour le solveur,
qui manipule des centaines de milliers d'états.
"""

from __future__ import annotations

from typing import Iterable

RANKS = "A23456789TJQK"
SUITS = "CDHS"
SUIT_SYMBOLS = "♣♦♥♠"
SUIT_NAMES_FR = {
    0: "trèfle",
    1: "carreau",
    2: "cœur",
    3: "pique",
}
SUIT_NAMES_FR_PLURAL = {
    0: "trèfles",
    1: "carreaux",
    2: "cœurs",
    3: "piques",
}

CLUBS = 0
DIAMONDS = 1
HEARTS = 2
SPADES = 3
RED_SUITS = frozenset((DIAMONDS, HEARTS))
BLACK_SUITS = frozenset((CLUBS, SPADES))

ACE = 1
KING = 13

#: Rangs dont la montée en fondation est toujours considérée comme sûre.
ALWAYS_SAFE_RANKS = frozenset((ACE, 2))


class Card(int):
    """Une carte de 52 cartes, encodée comme un entier de 0 à 51."""

    __slots__ = ()

    def __new__(cls, code: int) -> "Card":
        if not 0 <= int(code) < 52:
            raise ValueError(f"Code de carte invalide : {code!r}")
        return int.__new__(cls, int(code))

    @classmethod
    def make(cls, rank: int, suit: int) -> "Card":
        """Construit une carte depuis un rang (1..13) et une couleur (0..3)."""
        if not 1 <= rank <= 13:
            raise ValueError(f"Rang invalide : {rank!r}")
        if not 0 <= suit <= 3:
            raise ValueError(f"Couleur invalide : {suit!r}")
        return cls((rank - 1) * 4 + suit)

    @classmethod
    def parse(cls, text: str) -> "Card":
        """Analyse une notation telle que ``AC``, ``TH``, ``10D`` ou ``J♠``."""
        value = text.strip().upper()
        if not value:
            raise ValueError("Carte vide")
        # Symboles Unicode éventuels.
        value = value.replace("♣", "C").replace("♦", "D").replace("♥", "H").replace("♠", "S")
        suit_char = value[-1]
        rank_text = value[:-1]
        if rank_text == "10":
            rank_text = "T"
        if suit_char not in SUITS or len(rank_text) != 1:
            raise ValueError(f"Notation de carte invalide : {text!r}")
        try:
            rank = RANKS.index(rank_text) + 1
        except ValueError as exc:
            raise ValueError(f"Rang invalide : {text!r}") from exc
        return cls.make(rank, SUITS.index(suit_char))

    @property
    def rank(self) -> int:
        """Rang, de 1 (As) à 13 (Roi)."""
        return int(self) // 4 + 1

    @property
    def suit(self) -> int:
        """Couleur, de 0 (♣) à 3 (♠)."""
        return int(self) % 4

    @property
    def color(self) -> str:
        """``"red"`` ou ``"black"``."""
        return "red" if self.suit in RED_SUITS else "black"

    @property
    def is_red(self) -> bool:
        """Vrai pour un carreau ou un cœur."""
        return self.suit in RED_SUITS

    @property
    def code(self) -> str:
        """Notation courte, par exemple ``JD`` ou ``TH``."""
        return f"{RANKS[self.rank - 1]}{SUITS[self.suit]}"

    @property
    def label_fr(self) -> str:
        """Libellé français, par exemple « Valet de carreau »."""
        names = {
            1: "As",
            11: "Valet",
            12: "Dame",
            13: "Roi",
        }
        rank = names.get(self.rank, str(self.rank))
        suit = SUIT_NAMES_FR[self.suit]
        return f"{rank} de {suit}"

    @property
    def symbol(self) -> str:
        """Rang suivi du symbole de couleur, par exemple ``10♥``."""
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
        return "V"
    if rank == 12:
        return "D"
    if rank == 13:
        return "R"
    return str(rank)


def card_from_code(code: int) -> Card:
    """Convertit un entier 0..51 en ``Card`` (raccourci du solveur)."""
    return Card(code)


def make_deck() -> list[Card]:
    """Renvoie le paquet ordonné : AC, AD, AH, AS, 2C, … KS."""
    return [Card(i) for i in range(52)]


def parse_cards(text: str) -> list[Card]:
    """Analyse une suite de cartes séparées par des espaces ou des virgules."""
    cleaned = text.replace(",", " ")
    return [Card.parse(part) for part in cleaned.split()]


def sort_cards(cards: Iterable[Card]) -> tuple[Card, ...]:
    """Trie par rang puis couleur (utile pour un affichage stable)."""
    return tuple(sorted(cards, key=lambda card: (card.rank, card.suit)))
