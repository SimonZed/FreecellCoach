"""Règles du FreeCell : coups légaux, supermove et auto-play sécuritaire.

Toutes les fonctions sont pures : elles reçoivent un état immuable et
renvoient un nouvel état. Le serveur peut donc valider chaque coup sans
jamais faire confiance au client.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal

from .cards import ACE, ALWAYS_SAFE_RANKS, BLACK_SUITS, KING, RED_SUITS, Card
from .state import State

SourceKind = Literal["column", "freecell"]
DestKind = Literal["column", "freecell", "foundation"]


class IllegalMove(ValueError):
    """Coup refusé par les règles."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True, slots=True)
class Move:
    """Un coup. ``count`` > 1 représente un supermove de plusieurs cartes."""

    source: SourceKind
    source_index: int
    dest: DestKind
    dest_index: int
    count: int = 1

    def __post_init__(self) -> None:
        if self.source not in ("column", "freecell"):
            raise ValueError(f"Source inconnue : {self.source!r}")
        if self.dest not in ("column", "freecell", "foundation"):
            raise ValueError(f"Destination inconnue : {self.dest!r}")
        if self.count < 1:
            raise ValueError("Un coup déplace au moins une carte")

    def to_dict(self) -> dict[str, object]:
        """Forme JSON minimale (les cartes sont ajoutées par ``describe_move``)."""
        return {
            "source": self.source,
            "source_index": self.source_index,
            "dest": self.dest,
            "dest_index": self.dest_index,
            "count": self.count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Move":
        """Reconstruit un coup reçu du client."""
        return cls(
            source=str(data["source"]),  # type: ignore[arg-type]
            source_index=int(data["source_index"]),  # type: ignore[arg-type]
            dest=str(data["dest"]),  # type: ignore[arg-type]
            dest_index=int(data.get("dest_index", 0)),  # type: ignore[arg-type]
            count=int(data.get("count", 1)),  # type: ignore[arg-type]
        )


# ----------------------------------------------------------------------
# Lecture de l'état
# ----------------------------------------------------------------------
def opposite_suits(suit: int) -> tuple[int, int]:
    """Les deux couleurs opposées à ``suit`` (trèfle/pique ou carreau/cœur)."""
    if suit in RED_SUITS:
        return (0, 3)
    return (1, 2)


def can_stack(card: Card, on_card: Card) -> bool:
    """Vrai si ``card`` peut être posée sur ``on_card`` (rang -1, autre couleur)."""
    return card.rank == on_card.rank - 1 and card.is_red != on_card.is_red


def is_valid_sequence(cards: Iterable[Card]) -> bool:
    """Vrai si les cartes forment une séquence décroissante alternée."""
    sequence = tuple(cards)
    return all(
        can_stack(sequence[index], sequence[index - 1])
        for index in range(1, len(sequence))
    )


def movable_sequence_lengths(state: State, column_index: int) -> int:
    """Longueur de la plus longue séquence valide au sommet d'une colonne."""
    column = state.columns[column_index]
    if not column:
        return 0
    length = 1
    while length < len(column):
        upper = column[-length]
        lower = column[-length - 1]
        if not can_stack(upper, lower):
            break
        length += 1
    return length


def foundation_accepts(state: State, card: Card) -> bool:
    """Vrai si la carte est la suivante attendue sur sa fondation."""
    return state.foundations[card.suit] == card.rank - 1


def safe_for_foundation(state: State, card: Card) -> bool:
    """Applique la règle d'auto-play sécuritaire.

    - As et 2 : toujours sûrs ;
    - rang R ≥ 3 : seulement si les deux cartes de rang R-1 de couleur
      opposée sont déjà en fondation.
    """
    if not foundation_accepts(state, card):
        return False
    if card.rank in ALWAYS_SAFE_RANKS:
        return True
    opposite = opposite_suits(card.suit)
    return all(state.foundations[suit] >= card.rank - 1 for suit in opposite)


def find_card(state: State, card: Card) -> tuple[str, int, int] | None:
    """Localise une carte : (type, index, profondeur depuis le sommet)."""
    for column_index, column in enumerate(state.columns):
        for offset, current in enumerate(reversed(column)):
            if current == card:
                return ("column", column_index, offset)
    for cell_index, current in enumerate(state.freecells):
        if current == card:
            return ("freecell", cell_index, 0)
    return None


# ----------------------------------------------------------------------
# Génération des coups
# ----------------------------------------------------------------------
def legal_moves(
    state: State,
    *,
    include_foundations: bool = True,
    collapse_empty: bool = False,
) -> list[Move]:
    """Énumère les coups légaux.

    Args:
        state: Position courante.
        include_foundations: Inclure les montées en fondation.
        collapse_empty: Ne proposer qu'une seule colonne vide et une seule
            cellule vide comme destination (indispensable au solveur, car
            elles sont interchangeables).
    """
    moves: list[Move] = []
    empty_columns = list(state.empty_columns)
    empty_freecells = list(state.empty_freecells)
    empty_column_destinations = empty_columns[:1] if collapse_empty else empty_columns
    empty_cell_destinations = empty_freecells[:1] if collapse_empty else empty_freecells

    # --- Depuis les colonnes ------------------------------------------
    for source_index, column in enumerate(state.columns):
        if not column:
            continue
        top = column[-1]

        if include_foundations and foundation_accepts(state, top):
            moves.append(Move("column", source_index, "foundation", top.suit, 1))

        for cell_index in empty_cell_destinations:
            moves.append(Move("column", source_index, "freecell", cell_index, 1))

        sequence_limit = movable_sequence_lengths(state, source_index)

        # Colonnes non vides : tester les différentes longueurs de séquence.
        for dest_index, destination in enumerate(state.columns):
            if dest_index == source_index or not destination:
                continue
            dest_top = destination[-1]
            capacity = state.supermove_capacity(destination_is_empty=False)
            max_move = min(sequence_limit, capacity)
            for count in range(1, max_move + 1):
                if can_stack(column[-count], dest_top):
                    moves.append(Move("column", source_index, "column", dest_index, count))

        # Colonnes vides : toutes les longueurs jusqu'à la capacité sont
        # acceptées. On évite le simple transfert d'une colonne entière vers
        # une autre colonne vide (état équivalent).
        for dest_index in empty_column_destinations:
            if dest_index == source_index:
                continue
            capacity = state.supermove_capacity(destination_is_empty=True)
            max_move = min(sequence_limit, capacity, len(column))
            if collapse_empty:
                max_move = min(max_move, len(column) - 1)
            for count in range(1, max_move + 1):
                moves.append(Move("column", source_index, "column", dest_index, count))

    # --- Depuis les cellules libres -----------------------------------
    for cell_index, card in enumerate(state.freecells):
        if card is None:
            continue
        if include_foundations and foundation_accepts(state, card):
            moves.append(Move("freecell", cell_index, "foundation", card.suit, 1))
        for dest_index, destination in enumerate(state.columns):
            if destination:
                if can_stack(card, destination[-1]):
                    moves.append(Move("freecell", cell_index, "column", dest_index, 1))
            elif dest_index in empty_column_destinations:
                moves.append(Move("freecell", cell_index, "column", dest_index, 1))
    return moves


def legal_destinations(state: State, source: SourceKind, source_index: int, count: int = 1) -> list[Move]:
    """Liste les destinations légales pour une carte ou une séquence donnée."""
    return [
        move
        for move in legal_moves(state)
        if move.source == source and move.source_index == source_index and move.count == count
    ]


# ----------------------------------------------------------------------
# Application / validation
# ----------------------------------------------------------------------
def apply_move(state: State, move: Move) -> State:
    """Applique un coup et renvoie le nouvel état.

    Raises:
        IllegalMove: si le coup enfreint une règle.
    """
    count = move.count
    if count < 1:
        raise IllegalMove("Le nombre de cartes déplacées est invalide.")
    if move.source == "column":
        if not 0 <= move.source_index < len(state.columns):
            raise IllegalMove("Colonne source invalide.")
        source_column = state.columns[move.source_index]
        if not source_column:
            raise IllegalMove("La colonne source est vide.")
        if count > len(source_column):
            raise IllegalMove("Pas assez de cartes dans la colonne source.")
        cards = source_column[-count:]
        if len(cards) > 1 and not is_valid_sequence(cards):
            raise IllegalMove("Les cartes ne forment pas une séquence déplaçable.")
        remaining = source_column[:-count]
    elif move.source == "freecell":
        if count != 1:
            raise IllegalMove("Une cellule libre ne contient qu'une carte.")
        if not 0 <= move.source_index < len(state.freecells):
            raise IllegalMove("Cellule libre source invalide.")
        card = state.freecells[move.source_index]
        if card is None:
            raise IllegalMove("La cellule libre source est vide.")
        cards = (card,)
        remaining = ()
    else:
        raise IllegalMove("Source inconnue.")

    moved_card = cards[0]
    columns = list(state.columns)

    if move.dest == "foundation":
        if count != 1:
            raise IllegalMove("Une seule carte peut monter en fondation.")
        if move.dest_index not in (0, 1, 2, 3):
            raise IllegalMove("Fondation inconnue.")
        if moved_card.suit != move.dest_index:
            raise IllegalMove("La carte ne correspond pas à cette fondation.")
        if not foundation_accepts(state, moved_card):
            raise IllegalMove(
                f"La fondation attend {_expected_foundation_card(state, move.dest_index)}."
            )
        foundations = list(state.foundations)
        foundations[move.dest_index] += 1
        freecells = list(state.freecells)
        if move.source == "column":
            columns[move.source_index] = remaining
        else:
            freecells[move.source_index] = None
        return State(
            columns=tuple(columns),
            freecells=tuple(freecells),
            foundations=tuple(foundations),  # type: ignore[arg-type]
        )

    if move.dest == "freecell":
        if count != 1:
            raise IllegalMove("Une cellule libre ne peut recevoir qu'une carte.")
        if not 0 <= move.dest_index < len(state.freecells):
            raise IllegalMove("Cellule libre de destination invalide.")
        if state.freecells[move.dest_index] is not None:
            raise IllegalMove("La cellule libre de destination est occupée.")
        freecells = list(state.freecells)
        freecells[move.dest_index] = moved_card
        if move.source == "column":
            columns[move.source_index] = remaining
        else:
            freecells[move.source_index] = None
        return State(
            columns=tuple(columns),
            freecells=tuple(freecells),
            foundations=state.foundations,
        )

    if move.dest == "column":
        if not 0 <= move.dest_index < len(state.columns):
            raise IllegalMove("Colonne de destination invalide.")
        if move.dest_index == move.source_index and move.source == "column":
            raise IllegalMove("La source et la destination sont identiques.")
        destination = state.columns[move.dest_index]
        is_empty = not destination
        if not is_empty:
            if not can_stack(moved_card, destination[-1]):
                raise IllegalMove("Cette carte ne peut pas aller sur la colonne visée.")
        capacity = state.supermove_capacity(destination_is_empty=is_empty)
        if count > capacity:
            raise IllegalMove(
                f"Vous ne pouvez déplacer que {capacity} carte(s) à la fois ici."
            )
        columns[move.dest_index] = destination + cards
        if move.source == "column":
            columns[move.source_index] = remaining
            freecells = state.freecells
        else:
            freecells_list = list(state.freecells)
            freecells_list[move.source_index] = None
            freecells = tuple(freecells_list)
        return State(
            columns=tuple(columns),
            freecells=freecells,
            foundations=state.foundations,
        )

    raise IllegalMove("Destination inconnue.")


def _expected_foundation_card(state: State, suit: int) -> str:
    from .cards import SUITS

    return f"{Card.make(state.foundations[suit] + 1, suit).code} ({SUITS[suit]})"


def auto_play_safe(state: State, *, limit: int = 52) -> tuple[State, list[Move]]:
    """Monte automatiquement les cartes dont la montée est sans risque.

    Returns:
        (nouvel état, liste des coups de fondation effectués)
    """
    moves: list[Move] = []
    current = state
    for _ in range(limit):
        candidate: Move | None = None
        # Les cartes basses d'abord, pour un journal lisible.
        candidates: list[tuple[int, Move]] = []
        for column_index, column in enumerate(current.columns):
            if column and safe_for_foundation(current, column[-1]):
                card = column[-1]
                candidates.append((card.rank * 4 + card.suit, Move("column", column_index, "foundation", card.suit, 1)))
        for cell_index, card in enumerate(current.freecells):
            if card is not None and safe_for_foundation(current, card):
                candidates.append((card.rank * 4 + card.suit, Move("freecell", cell_index, "foundation", card.suit, 1)))
        if not candidates:
            break
        candidates.sort(key=lambda item: item[0])
        _, candidate = candidates[0]
        current = apply_move(current, candidate)
        moves.append(candidate)
    return current, moves


def play_move(state: State, move: Move, *, auto_play: bool = True) -> tuple[State, list[Move]]:
    """Applique un coup puis, si demandé, l'auto-play sécuritaire.

    Returns:
        (nouvel état, coups automatiques effectués)
    """
    new_state = apply_move(state, move)
    if auto_play:
        return auto_play_safe(new_state)
    return new_state, []


def decompose_supermove(state: State, move: Move) -> list[Move]:
    """Décompose un supermove en coups unitaires réels (animation, historique).

    Un supermove n'est pas une suite de coups sur la même colonne : la carte
    du bas est bloquée par celles du dessus. On utilise donc les cellules
    libres puis les colonnes vides comme parking temporaire, exactement comme
    le joueur le ferait à la main.
    """
    if move.count == 1:
        return [move]
    if move.source != "column" or move.dest == "foundation":
        return [move]

    current = state
    source_column = current.columns[move.source_index]
    if len(source_column) < move.count:
        return [move]
    if not is_valid_sequence(source_column[-move.count :]):
        return [move]

    result: list[Move] = []
    parked: list[tuple[Card, str, int]] = []
    try:
        # 1. Garer les cartes du dessus, de la plus haute vers la plus basse.
        for _ in range(move.count - 1):
            source = current.columns[move.source_index]
            top = source[-1]
            empty_cell = current.empty_freecells[0] if current.empty_freecells else None
            if empty_cell is not None:
                unit = Move("column", move.source_index, "freecell", empty_cell, 1)
                parked.append((top, "freecell", empty_cell))
            else:
                empty_columns = [
                    index
                    for index in current.empty_columns
                    if index != move.source_index
                    and not (move.dest == "column" and index == move.dest_index)
                ]
                if not empty_columns:
                    # Décomposition impossible avec ce jeu de ressources :
                    # on renvoie le supermove atomique, que l'interface sait
                    # animer en bloc.
                    return [move]
                unit = Move("column", move.source_index, "column", empty_columns[0], 1)
                parked.append((top, "column", empty_columns[0]))
            current = apply_move(current, unit)
            result.append(unit)

        # 2. Déplacer la carte de base vers la destination.
        base_move = Move("column", move.source_index, move.dest, move.dest_index, 1)
        current = apply_move(current, base_move)
        result.append(base_move)

        # 3. Remettre les cartes garées, dans l'ordre inverse du parking.
        for _card, location, index in reversed(parked):
            if location == "freecell":
                unit = Move("freecell", index, move.dest, move.dest_index, 1)
            else:
                unit = Move("column", index, move.dest, move.dest_index, 1)
            current = apply_move(current, unit)
            result.append(unit)
    except IllegalMove:
        return [move]
    return result


def describe_move(state: State, move: Move) -> dict[str, object]:
    """Description JSON d'un coup, avec les cartes déplacées."""
    cards: list[Card] = []
    if move.source == "column":
        column = state.columns[move.source_index]
        cards = list(column[-move.count:]) if column else []
    elif move.source == "freecell":
        card = state.freecells[move.source_index]
        cards = [card] if card else []
    data = move.to_dict()
    data["cards"] = [card.code for card in cards]
    data["card"] = cards[0].code if cards else None
    data["label"] = move_label(state, move)
    return data


def move_label(state: State, move: Move) -> str:
    """Libellé français court d'un coup."""
    card = None
    if move.source == "column" and state.columns[move.source_index]:
        card = state.columns[move.source_index][-move.count]
    elif move.source == "freecell":
        card = state.freecells[move.source_index]
    card_text = card.label_fr if card else "carte"

    if move.dest == "foundation":
        return f"{card_text} en fondation"
    if move.dest == "freecell":
        return f"{card_text} en cellule libre"
    if move.dest == "column":
        prefix = f"{move.count} cartes" if move.count > 1 else card_text
        if not state.columns[move.dest_index]:
            return f"{prefix} vers la colonne {move.dest_index + 1} (vide)"
        return f"{prefix} sur {state.columns[move.dest_index][-1].label_fr}"
    return "Coup"


def is_reverse(previous: Move, current: Move) -> bool:
    """Vrai si ``current`` annule immédiatement ``previous``."""
    if previous.source == "column" and previous.dest == "column":
        return (
            current.source == "column"
            and current.dest == "column"
            and current.source_index == previous.dest_index
            and current.dest_index == previous.source_index
            and current.count == previous.count
        )
    if previous.source == "column" and previous.dest == "freecell":
        return (
            current.source == "freecell"
            and current.dest == "column"
            and current.source_index == previous.dest_index
            and current.dest_index == previous.source_index
        )
    if previous.source == "freecell" and previous.dest == "column":
        return (
            current.source == "column"
            and current.dest == "freecell"
            and current.source_index == previous.dest_index
            and current.dest_index == previous.source_index
        )
    return False


def king_on_empty_column(state: State) -> bool:
    """Vrai si au moins un roi occupe le fond d'une colonne non vide."""
    for column in state.columns:
        if column and column[0].rank == KING and len(column) == 1:
            return True
    return False


__all__ = [
    "IllegalMove",
    "Move",
    "apply_move",
    "auto_play_safe",
    "can_stack",
    "decompose_supermove",
    "describe_move",
    "find_card",
    "foundation_accepts",
    "is_reverse",
    "is_valid_sequence",
    "king_on_empty_column",
    "legal_destinations",
    "legal_moves",
    "movable_sequence_lengths",
    "move_label",
    "opposite_suits",
    "play_move",
    "safe_for_foundation",
]
