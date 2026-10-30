"""État immuable d'une partie de FreeCell.

Les colonnes sont stockées **de bas en haut**. Les quatre fondations sont
représentées par le nombre de cartes déjà posées pour chaque couleur (de 0
à 13) : une fondation est toujours ordonnée, donc le compteur suffit.

Le hash canonique ignore l'ordre des colonnes et des cellules libres. Deux
positions identiques à une permutation près sont donc le même état pour le
solveur, ce qui réduit considérablement l'espace de recherche.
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
    """Position complète et immuable d'une partie.

    Attributes:
        columns: Huit colonnes, chacune de bas en haut.
        freecells: Cellules libres (0 à 4), les emplacements vides valant None.
        foundations: Nombre de cartes en fondation pour ♣, ♦, ♥, ♠.
    """

    columns: tuple[tuple[Card, ...], ...]
    freecells: tuple[Card | None, ...] = (None, None, None, None)
    foundations: tuple[int, int, int, int] = (0, 0, 0, 0)

    def __post_init__(self) -> None:
        if len(self.columns) != COLUMN_COUNT:
            raise ValueError(f"Un état FreeCell doit avoir {COLUMN_COUNT} colonnes")
        if not 0 <= len(self.freecells) <= DEFAULT_FREECELLS:
            raise ValueError("Le nombre de cellules libres doit être compris entre 0 et 4")
        if len(self.foundations) != 4:
            raise ValueError("Il faut quatre fondations")
        for count in self.foundations:
            if not 0 <= count <= 13:
                raise ValueError("Compteur de fondation invalide")
        # Les cartes hors fondation doivent toutes être distinctes.
        cards_seen: set[int] = set()
        for column in self.columns:
            for card in column:
                if int(card) in cards_seen:
                    raise ValueError(f"Carte en double : {card}")
                cards_seen.add(int(card))
        for card in self.freecells:
            if card is not None:
                if int(card) in cards_seen:
                    raise ValueError(f"Carte en double : {card}")
                cards_seen.add(int(card))
        for suit, count in enumerate(self.foundations):
            for rank in range(1, count + 1):
                code = (rank - 1) * 4 + suit
                if code in cards_seen:
                    raise ValueError(f"Carte en fondation et sur le plateau : {Card(code)}")

    # ------------------------------------------------------------------
    # Constructeurs
    # ------------------------------------------------------------------
    @classmethod
    def from_deal(cls, deal_order: Sequence[Card], freecells_count: int = 4) -> "State":
        """Construit l'état initial depuis les 52 cartes dans l'ordre de donne.

        La première carte distribuée à une colonne en constitue le bas ; les
        suivantes sont empilées dessus, comme dans une vraie donne.
        """
        if len(deal_order) != 52:
            raise ValueError("Une donne doit contenir exactement 52 cartes")
        if len(set(deal_order)) != 52:
            raise ValueError("Une donne ne doit pas contenir de doublon")
        columns: list[list[Card]] = [[] for _ in range(COLUMN_COUNT)]
        for index, card in enumerate(deal_order):
            columns[index % COLUMN_COUNT].append(card)
        if not 0 <= freecells_count <= 4:
            raise ValueError("Le nombre de cellules libres doit être compris entre 0 et 4")
        return cls(
            columns=tuple(tuple(column) for column in columns),
            freecells=(None,) * freecells_count,
            foundations=(0, 0, 0, 0),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "State":
        """Reconstruit un état depuis sa forme JSON (voir ``to_dict``)."""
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
        """Importe un état exporté par ``to_text``."""
        return cls.from_dict(json.loads(text))

    # ------------------------------------------------------------------
    # Propriétés
    # ------------------------------------------------------------------
    @property
    def freecell_capacity(self) -> int:
        """Nombre de cellules libres de cette variante (0 à 4)."""
        return len(self.freecells)

    @property
    def empty_freecells(self) -> tuple[int, ...]:
        """Indices des cellules libres vides."""
        return tuple(index for index, card in enumerate(self.freecells) if card is None)

    @property
    def empty_columns(self) -> tuple[int, ...]:
        """Indices des colonnes vides."""
        return tuple(index for index, column in enumerate(self.columns) if not column)

    @property
    def foundation_total(self) -> int:
        """Nombre total de cartes déjà montées en fondation."""
        return sum(self.foundations)

    @property
    def is_won(self) -> bool:
        """Vrai si les 52 cartes sont aux fondations."""
        return self.foundation_total == 52

    def top(self, column_index: int) -> Card | None:
        """Carte au sommet d'une colonne, ou None si elle est vide."""
        column = self.columns[column_index]
        return column[-1] if column else None

    def foundation_top(self, suit: int) -> Card | None:
        """Dernière carte posée sur une fondation, ou None."""
        count = self.foundations[suit]
        return Card((count - 1) * 4 + suit) if count else None

    def compact_freecells(self) -> "State":
        """Regroupe les cartes en cellule dans les premiers emplacements.

        Les cellules sont interchangeables ; cette normalisation garantit que
        les indices renvoyés par un solveur restent valables dans la session.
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
        """Nombre maximum de cartes déplaçables en un seul supermove.

        Formule standard : ``(1 + cellules vides) × 2^(colonnes vides)``.
        Si la destination est une colonne vide, on la retire du décompte.
        """
        free = len(self.empty_freecells)
        empty_columns = len(self.empty_columns)
        if destination_is_empty:
            empty_columns = max(0, empty_columns - 1)
        return (1 + free) * (1 << empty_columns)

    # ------------------------------------------------------------------
    # Comparaison / sérialisation
    # ------------------------------------------------------------------
    def canonical_key(self) -> bytes:
        """Clé indépendante de l'ordre des colonnes et cellules libres."""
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
        """Hash hexadécimal stable de la position canonique (partage / tests)."""
        return zlib.crc32(self.canonical_key()).to_bytes(4, "big").hex()

    def to_dict(self) -> dict[str, Any]:
        """Représentation JSON destinée au frontend et à la base."""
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
        """Export compact partageable d'une position (JSON sur une ligne)."""
        return json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":"))

    def position_code(self) -> str:
        """Code court et URL-safe représentant la position complète."""
        raw = zlib.compress(self.to_text().encode("utf-8"), 9)
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    @classmethod
    def from_position_code(cls, code: str) -> "State":
        """Décode une position produite par ``position_code``."""
        padding = "=" * (-len(code) % 4)
        raw = zlib.decompress(base64.urlsafe_b64decode(code + padding))
        return cls.from_text(raw.decode("utf-8"))

    def __str__(self) -> str:
        return self.to_text()


def initial_state(freecells_count: int = 4) -> State:
    """Position d'une partie neuve, avant toute donne (vide, utile aux tests)."""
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
    """Construit un état à la main (tests, exercices, positions pédagogiques)."""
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
    """Alias lisible de ``State.from_deal``."""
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
