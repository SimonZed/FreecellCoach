"""Génération de donnes : algorithme Microsoft et donnes aléatoires.

L'algorithme Microsoft est celui documenté sur Rosetta Code (« Deal cards for
FreeCell ») et reproduit par Freecell Solver. La donne #1 sert de vecteur de
test dans les tests unitaires ; la donne #11982 est connue comme insoluble et
est refusée par l'application.
"""

from __future__ import annotations

import random
import secrets
from dataclasses import dataclass
from typing import Literal

from .cards import Card, make_deck
from .state import State

DealSource = Literal["ms", "random"]

#: Donnes Microsoft connues comme insolubles (au moins celles du cahier des charges).
KNOWN_UNSOLVABLE_MS: frozenset[int] = frozenset({11982})

MS_MIN = 1
MS_MAX = 1_000_000

#: Vecteur de test officiel de la donne Microsoft #1, dans l'ordre de donne
#: (la première ligne correspond au bas des colonnes).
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
    """Renvoie les 52 cartes de la donne Microsoft ``seed`` dans l'ordre de donne.

    L'ordre de donne est celui du bas vers le haut des colonnes : la première
    carte va au bas de la colonne 1, la suivante au bas de la colonne 2, etc.
    """
    if not isinstance(seed, int) or seed < 0:
        raise ValueError("Le numéro de donne doit être un entier positif")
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
    """Représentation en lignes de 8 cartes, pour vérifier le vecteur de test."""
    cards = ms_deal_order(seed)
    return [" ".join(card.code for card in cards[start : start + 8]) for start in range(0, 52, 8)]


def random_deal_order(seed: int | None = None) -> tuple[list[Card], int]:
    """Mélange standard avec une graine 64 bits reproductible.

    Returns:
        (ordre de donne, graine utilisée)
    """
    if seed is None:
        seed = secrets.randbits(64)
    rng = random.Random(seed)
    deck = make_deck()
    rng.shuffle(deck)
    return deck, seed


@dataclass(frozen=True, slots=True)
class Deal:
    """Une donne prête à jouer."""

    source: DealSource
    order: tuple[Card, ...]
    number: int | None = None
    seed: str | None = None
    freecells_count: int = 4

    def __post_init__(self) -> None:
        if len(self.order) != 52 or len(set(self.order)) != 52:
            raise ValueError("Une donne doit contenir les 52 cartes, sans doublon")

    @classmethod
    def from_ms(cls, number: int, freecells_count: int = 4) -> "Deal":
        """Donne Microsoft numérotée de 1 à 1 000 000."""
        if not MS_MIN <= number <= MS_MAX:
            raise ValueError(f"Le numéro doit être compris entre {MS_MIN} et {MS_MAX}")
        return cls(
            source="ms",
            order=tuple(ms_deal_order(number)),
            number=number,
            freecells_count=freecells_count,
        )

    @classmethod
    def from_random(cls, seed: int | None = None, freecells_count: int = 4) -> "Deal":
        """Donne aléatoire reproductible à partir d'une graine 64 bits."""
        order, used_seed = random_deal_order(seed)
        return cls(
            source="random",
            order=tuple(order),
            seed=str(used_seed),
            freecells_count=freecells_count,
        )

    @property
    def is_known_unsolvable(self) -> bool:
        """Vrai si la donne fait partie de la liste noire connue."""
        return self.source == "ms" and self.number in KNOWN_UNSOLVABLE_MS

    @property
    def identifier(self) -> str:
        """Identifiant lisible : ``MS 123`` ou ``ALÉA 456...``."""
        if self.source == "ms":
            return f"MS {self.number}"
        return f"ALÉA {self.seed}"

    @property
    def label(self) -> str:
        """Identifiant affiché dans l'interface."""
        return f"Donne Microsoft n° {self.number}" if self.source == "ms" else f"Donne aléatoire (graine {self.seed})"

    def initial_state(self, freecells_count: int | None = None) -> State:
        """État initial correspondant, avec éventuellement moins de cellules."""
        count = self.freecells_count if freecells_count is None else freecells_count
        return State.from_deal(self.order, freecells_count=count)

    def to_dict(self) -> dict[str, object]:
        """Métadonnées JSON (sans l'état)."""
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
    """Reconstruit une donne à partir d'un état initial (import / tests)."""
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
