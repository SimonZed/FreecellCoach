"""FreeCell rules: legal moves, supermove and safe auto-play.

All functions are pure: they receive an immutable state and return a new
state. The server can therefore validate every move without ever trusting the
client. ``transpose_moves`` rewrites a solution for a position that holds the same
cards in another order of columns or free cells.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal

from .cards import ALWAYS_SAFE_RANKS, KING, RED_SUITS, Card
from .state import State

SourceKind = Literal["column", "freecell"]
DestKind = Literal["column", "freecell", "foundation"]


class IllegalMove(ValueError):
    """Move rejected by the rules."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True, slots=True)
class Move:
    """A move. ``count`` > 1 represents a multi-card supermove."""

    source: SourceKind
    source_index: int
    dest: DestKind
    dest_index: int
    count: int = 1

    def __post_init__(self) -> None:
        if self.source not in ("column", "freecell"):
            raise ValueError(f"Unknown source: {self.source!r}")
        if self.dest not in ("column", "freecell", "foundation"):
            raise ValueError(f"Unknown destination: {self.dest!r}")
        if self.count < 1:
            raise ValueError("A move moves at least one card")

    def to_dict(self) -> dict[str, object]:
        """Minimal JSON form (cards are added by ``describe_move``)."""
        return {
            "source": self.source,
            "source_index": self.source_index,
            "dest": self.dest,
            "dest_index": self.dest_index,
            "count": self.count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Move":
        """Rebuild a move received from the client."""
        return cls(
            source=str(data["source"]),  # type: ignore[arg-type]
            source_index=int(data["source_index"]),  # type: ignore[arg-type]
            dest=str(data["dest"]),  # type: ignore[arg-type]
            dest_index=int(data.get("dest_index", 0)),  # type: ignore[arg-type]
            count=int(data.get("count", 1)),  # type: ignore[arg-type]
        )


# ----------------------------------------------------------------------
# Reading the state
# ----------------------------------------------------------------------
def opposite_suits(suit: int) -> tuple[int, int]:
    """The two suits opposite to ``suit`` (clubs/spades or diamonds/hearts)."""
    if suit in RED_SUITS:
        return (0, 3)
    return (1, 2)


def can_stack(card: Card, on_card: Card) -> bool:
    """True if ``card`` can be placed on ``on_card`` (rank -1, other color)."""
    return card.rank == on_card.rank - 1 and card.is_red != on_card.is_red


def is_valid_sequence(cards: Iterable[Card]) -> bool:
    """True if the cards form a descending alternating sequence."""
    sequence = tuple(cards)
    return all(
        can_stack(sequence[index], sequence[index - 1])
        for index in range(1, len(sequence))
    )


def movable_sequence_lengths(state: State, column_index: int) -> int:
    """Length of the longest valid sequence at the top of a column."""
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
    """True if the card is the next expected card on its foundation."""
    return state.foundations[card.suit] == card.rank - 1


def safe_for_foundation(state: State, card: Card) -> bool:
    """Apply the safe auto-play rule.

    - Aces and 2s: always safe;
    - rank R ≥ 3: only if both rank R-1 cards of the opposite color are
      already on the foundations.
    """
    if not foundation_accepts(state, card):
        return False
    if card.rank in ALWAYS_SAFE_RANKS:
        return True
    opposite = opposite_suits(card.suit)
    return all(state.foundations[suit] >= card.rank - 1 for suit in opposite)


def find_card(state: State, card: Card) -> tuple[str, int, int] | None:
    """Locate a card: (type, index, depth from the top)."""
    for column_index, column in enumerate(state.columns):
        for offset, current in enumerate(reversed(column)):
            if current == card:
                return ("column", column_index, offset)
    for cell_index, current in enumerate(state.freecells):
        if current == card:
            return ("freecell", cell_index, 0)
    return None


# ----------------------------------------------------------------------
# Move generation
# ----------------------------------------------------------------------
def legal_moves(
    state: State,
    *,
    include_foundations: bool = True,
    collapse_empty: bool = False,
) -> list[Move]:
    """Enumerate legal moves.

    Args:
        state: Current position.
        include_foundations: Include foundation moves.
        collapse_empty: Offer only one empty column and one empty cell as
            destinations (required by the solver, since they are
            interchangeable).
    """
    moves: list[Move] = []
    empty_columns = list(state.empty_columns)
    empty_freecells = list(state.empty_freecells)
    empty_column_destinations = empty_columns[:1] if collapse_empty else empty_columns
    empty_cell_destinations = empty_freecells[:1] if collapse_empty else empty_freecells

    # --- From the columns ---------------------------------------------
    for source_index, column in enumerate(state.columns):
        if not column:
            continue
        top = column[-1]

        if include_foundations and foundation_accepts(state, top):
            moves.append(Move("column", source_index, "foundation", top.suit, 1))

        for cell_index in empty_cell_destinations:
            moves.append(Move("column", source_index, "freecell", cell_index, 1))

        sequence_limit = movable_sequence_lengths(state, source_index)

        # Non-empty columns: try the different sequence lengths.
        for dest_index, destination in enumerate(state.columns):
            if dest_index == source_index or not destination:
                continue
            dest_top = destination[-1]
            capacity = state.supermove_capacity(destination_is_empty=False)
            max_move = min(sequence_limit, capacity)
            for count in range(1, max_move + 1):
                if can_stack(column[-count], dest_top):
                    moves.append(Move("column", source_index, "column", dest_index, count))

        # Empty columns: all lengths up to the capacity are accepted. Avoid
        # simply transferring a whole column to another empty column
        # (equivalent state).
        for dest_index in empty_column_destinations:
            if dest_index == source_index:
                continue
            capacity = state.supermove_capacity(destination_is_empty=True)
            max_move = min(sequence_limit, capacity, len(column))
            if collapse_empty:
                max_move = min(max_move, len(column) - 1)
            for count in range(1, max_move + 1):
                moves.append(Move("column", source_index, "column", dest_index, count))

    # --- From the free cells ------------------------------------------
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
    """List legal destinations for a given card or sequence."""
    return [
        move
        for move in legal_moves(state)
        if move.source == source and move.source_index == source_index and move.count == count
    ]


# ----------------------------------------------------------------------
# Application / validation
# ----------------------------------------------------------------------
def apply_move(state: State, move: Move) -> State:
    """Apply a move and return the new state.

    Raises:
        IllegalMove: if the move breaks a rule.
    """
    count = move.count
    if count < 1:
        raise IllegalMove("Invalid number of moved cards.")
    if move.source == "column":
        if not 0 <= move.source_index < len(state.columns):
            raise IllegalMove("Invalid source column.")
        source_column = state.columns[move.source_index]
        if not source_column:
            raise IllegalMove("The source column is empty.")
        if count > len(source_column):
            raise IllegalMove("Not enough cards in the source column.")
        cards = source_column[-count:]
        if len(cards) > 1 and not is_valid_sequence(cards):
            raise IllegalMove("The cards do not form a movable sequence.")
        remaining = source_column[:-count]
    elif move.source == "freecell":
        if count != 1:
            raise IllegalMove("A free cell holds only one card.")
        if not 0 <= move.source_index < len(state.freecells):
            raise IllegalMove("Invalid source free cell.")
        card = state.freecells[move.source_index]
        if card is None:
            raise IllegalMove("The source free cell is empty.")
        cards = (card,)
        remaining = ()
    else:
        raise IllegalMove("Unknown source.")

    moved_card = cards[0]
    columns = list(state.columns)

    if move.dest == "foundation":
        if count != 1:
            raise IllegalMove("Only one card can move to the foundation.")
        if move.dest_index not in (0, 1, 2, 3):
            raise IllegalMove("Unknown foundation.")
        if moved_card.suit != move.dest_index:
            raise IllegalMove("The card does not match this foundation.")
        if not foundation_accepts(state, moved_card):
            raise IllegalMove(
                f"The foundation expects {_expected_foundation_card(state, move.dest_index)}."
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
            raise IllegalMove("A free cell can only receive one card.")
        if not 0 <= move.dest_index < len(state.freecells):
            raise IllegalMove("Invalid destination free cell.")
        if state.freecells[move.dest_index] is not None:
            raise IllegalMove("The destination free cell is occupied.")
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
            raise IllegalMove("Invalid destination column.")
        if move.dest_index == move.source_index and move.source == "column":
            raise IllegalMove("The source and destination are the same.")
        destination = state.columns[move.dest_index]
        is_empty = not destination
        if not is_empty:
            if not can_stack(moved_card, destination[-1]):
                raise IllegalMove("This card cannot go onto the target column.")
        capacity = state.supermove_capacity(destination_is_empty=is_empty)
        if count > capacity:
            raise IllegalMove(
                f"You can only move {capacity} card(s) at a time here."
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

    raise IllegalMove("Unknown destination.")


def _expected_foundation_card(state: State, suit: int) -> str:
    from .cards import SUITS

    return f"{Card.make(state.foundations[suit] + 1, suit).code} ({SUITS[suit]})"


def auto_play_safe(state: State, *, limit: int = 52) -> tuple[State, list[Move]]:
    """Automatically move cards whose foundation move is safe.

    Returns:
        (new state, list of foundation moves performed)
    """
    moves: list[Move] = []
    current = state
    for _ in range(limit):
        candidate: Move | None = None
        # Low cards first, for a readable journal.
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
    """Apply a move, then optionally safe auto-play.

    Returns:
        (new state, automatic moves performed)
    """
    new_state = apply_move(state, move)
    if auto_play:
        return auto_play_safe(new_state)
    return new_state, []


def decompose_supermove(state: State, move: Move) -> list[Move]:
    """Split a supermove into real unit moves (animation, history).

    A supermove is not a series of moves on the same column: the bottom card
    is blocked by the ones above it. Free cells and then empty columns are
    therefore used as temporary parking, exactly as a player would do by hand.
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
        # 1. Park the top cards, from highest to lowest.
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
                    # Decomposition impossible with this set of resources:
                    # return the atomic supermove, which the interface knows
                    # how to animate as a block.
                    return [move]
                unit = Move("column", move.source_index, "column", empty_columns[0], 1)
                parked.append((top, "column", empty_columns[0]))
            current = apply_move(current, unit)
            result.append(unit)

        # 2. Move the bottom card to the destination.
        base_move = Move("column", move.source_index, move.dest, move.dest_index, 1)
        current = apply_move(current, base_move)
        result.append(base_move)

        # 3. Put the parked cards back, in reverse parking order.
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
    """JSON description of a move, including the moved cards."""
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
    """Short display label for a move."""
    card = None
    if move.source == "column" and state.columns[move.source_index]:
        card = state.columns[move.source_index][-move.count]
    elif move.source == "freecell":
        card = state.freecells[move.source_index]
    card_text = card.label if card else "card"

    if move.dest == "foundation":
        return f"{card_text} to the foundation"
    if move.dest == "freecell":
        return f"{card_text} to a free cell"
    if move.dest == "column":
        prefix = f"{move.count} cards" if move.count > 1 else card_text
        if not state.columns[move.dest_index]:
            return f"{prefix} to column {move.dest_index + 1} (empty)"
        return f"{prefix} onto {state.columns[move.dest_index][-1].label}"
    return "Move"


def transpose_moves(moves: list[Move], start: State, target: State) -> list[Move]:
    """Rewrite moves valid from ``start`` so that they are valid from ``target``.

    The two positions hold the same cards, but their columns or their free
    cells may be in a different order: this is what the canonical key ignores.
    A solution known for one of them would otherwise point at the wrong column
    or the wrong cell in the other.
    """
    if start == target:
        return list(moves)
    remaining = list(range(len(target.columns)))
    column_of: list[int] = []
    for column in start.columns:
        index = next(i for i in remaining if target.columns[i] == column)
        remaining.remove(index)
        column_of.append(index)
    result: list[Move] = []
    for move in moves:
        source_index, dest_index = move.source_index, move.dest_index
        if move.source == "column":
            source_index = column_of[source_index]
        else:
            source_index = target.freecells.index(start.freecells[source_index])
        if move.dest == "column":
            dest_index = column_of[dest_index]
        elif move.dest == "freecell":
            dest_index = target.empty_freecells[0]
        moved = Move(move.source, source_index, move.dest, dest_index, move.count)
        start, target = apply_move(start, move), apply_move(target, moved)
        result.append(moved)
    return result


def is_reverse(previous: Move, current: Move) -> bool:
    """True if ``current`` immediately undoes ``previous``."""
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
    """True if at least one king sits at the bottom of a non-empty column."""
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
    "transpose_moves",
]
