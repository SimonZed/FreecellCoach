"""Saved form of the game in progress.

What this module does, exactly:

* ``pack_session`` turns a live ``GameSession`` into JSON text: deal, position
  on the board, undo and redo history, journal, errors, hints, mode, playing
  time, last safe move and the solution known for the current position;
* ``unpack_session`` checks that text and rebuilds the same ``GameSession``.

It never touches the database and never runs the solver: ``GameService``
decides when to save and where.

Size matters because the game is saved after every move. Each snapshot of the
history holds complete copies of the journal, so writing them as they are would
grow with the square of the number of moves. Journal lines are therefore stored
once, and each snapshot only says how many lines it shares with the previous
one, then lists the others by number.
"""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING, Any

from engine.cards import Card
from engine.rules import Move, transpose_moves
from engine.state import State

if TYPE_CHECKING:
    from game_service import GameSession, SessionSnapshot

FORMAT = 1
_LISTS = ("player_moves", "entries", "errors")


class SavedGameError(ValueError):
    """The saved game is unreadable, inconsistent or already finished."""


def _pack_state(state: State) -> list[Any]:
    return [
        ["".join(card.code for card in column) for column in state.columns],
        [card.code if card is not None else None for card in state.freecells],
        list(state.foundations),
    ]


def _unpack_state(data: list[Any]) -> State:
    columns, freecells, foundations = data
    state = State(
        columns=tuple(
            tuple(Card.parse(text[index : index + 2]) for index in range(0, len(text), 2))
            for text in columns
        ),
        freecells=tuple(Card.parse(code) if code else None for code in freecells),
        foundations=tuple(int(count) for count in foundations),  # type: ignore[arg-type]
    )
    cards = (
        sum(len(column) for column in state.columns)
        + sum(card is not None for card in state.freecells)
        + state.foundation_total
    )
    if cards != 52:
        raise SavedGameError(f"{cards} cards instead of 52")
    return state


def pack_session(session: "GameSession") -> str:
    """Serialize a game in progress to JSON text."""
    # The snapshots in playing order, so that neighbours share most lines.
    snapshots = [*session.history, session.snapshot(), *reversed(session.future)]
    if session.last_safe is not None:
        snapshots.append(session.last_safe)

    items: list[dict[str, Any]] = []
    numbers: dict[int, int] = {}

    def number_of(item: dict[str, Any]) -> int:
        # The same line is the same object in every snapshot.
        number = numbers.get(id(item))
        if number is None:
            number = numbers[id(item)] = len(items)
            items.append(item)
        return number

    packed: list[list[Any]] = []
    previous: dict[str, list[int]] = {name: [] for name in _LISTS}
    for snapshot in snapshots:
        row: list[Any] = [
            _pack_state(snapshot.state),
            snapshot.hints,
            snapshot.full_hints,
            round(snapshot.elapsed, 1),
            snapshot.state.canonical_key() in session.safe_snapshots,
        ]
        for name in _LISTS:
            current = [number_of(item) for item in getattr(snapshot, name)]
            shared = 0
            for old, new in zip(previous[name], current):
                if old != new:
                    break
                shared += 1
            row.append([shared, current[shared:]])
            previous[name] = current
        packed.append(row)

    solution = session.solution_cache.get(session.state.canonical_key())
    solution_moves = (
        transpose_moves(solution.moves, solution.start, session.state) if solution else None
    )
    # A pending check is not worth keeping: it is started again on resume.
    check = None if session.check.get("status") == "pending" else session.check
    return json.dumps(
        {
            "format": FORMAT,
            "id": session.id,
            "game_id": session.db_game_id,
            "deal_id": session.deal_row["id"],
            "initial": _pack_state(session.initial_state),
            "mode": session.mode,
            "no_net": session.no_net,
            "auto_play": session.auto_play,
            "proven_lost": session.proven_lost,
            "current": len(session.history),
            "redo": len(session.future),
            "last_safe": session.last_safe is not None,
            "items": items,
            "snapshots": packed,
            "check": check,
            "solution": [move.to_dict() for move in solution_moves] if solution_moves else None,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )


def saved_deal_id(text: str) -> int:
    """Number of the row of the deal being played."""
    try:
        return int(json.loads(text)["deal_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SavedGameError(f"unreadable saved game: {exc}") from exc


def unpack_session(text: str, deal_row: dict[str, Any]) -> "GameSession":
    """Rebuild a game in progress, or raise :class:`SavedGameError`."""
    from game_service import CachedSolution, GameSession, SessionSnapshot

    try:
        data = json.loads(text)
        if data["format"] != FORMAT:
            raise SavedGameError(f"unknown format {data['format']}")
        items = data["items"]
        snapshots: list[SessionSnapshot] = []
        safe: dict[bytes, SessionSnapshot] = {}
        previous: dict[str, list[int]] = {name: [] for name in _LISTS}
        for state, hints, full_hints, elapsed, is_safe, *lists in data["snapshots"]:
            lines: dict[str, list[dict[str, Any]]] = {}
            for name, (shared, rest) in zip(_LISTS, lists, strict=True):
                previous[name] = previous[name][:shared] + rest
                lines[name] = [items[number] for number in previous[name]]
            snapshot = SessionSnapshot(
                state=_unpack_state(state),
                hints=int(hints),
                full_hints=int(full_hints),
                elapsed=float(elapsed),
                **lines,
            )
            snapshots.append(snapshot)
            if is_safe:
                safe[snapshot.state.canonical_key()] = snapshot

        current, redo = int(data["current"]), int(data["redo"])
        if len(snapshots) != current + 1 + redo + bool(data["last_safe"]):
            raise SavedGameError("incomplete history")
        here = snapshots[current]
        if here.state.is_won:
            raise SavedGameError("this game is already won")
        initial = _unpack_state(data["initial"])
        if len({s.state.freecell_capacity for s in snapshots} | {initial.freecell_capacity}) != 1:
            raise SavedGameError("the number of free cells changes during the game")

        session = GameSession(
            id=str(data["id"]),
            db_game_id=int(data["game_id"]),
            deal_row=deal_row,
            initial_state=initial,
            state=here.state,
            mode=str(data["mode"]),
            no_net=bool(data["no_net"]),
            auto_play=bool(data["auto_play"]),
            # The time spent with the application closed does not count.
            started_monotonic=time.monotonic() - here.elapsed,
            history=snapshots[:current],
            future=snapshots[current + 1 : current + 1 + redo][::-1],
            last_safe=snapshots[-1] if data["last_safe"] else None,
            safe_snapshots=safe,
        )
        session.restore(here)
        session.proven_lost = bool(data["proven_lost"])
        session.check = dict(data["check"]) if data["check"] else {"status": "pending"}
        if data["solution"]:
            session.solution_cache[here.state.canonical_key()] = CachedSolution(
                [Move.from_dict(move) for move in data["solution"]], here.state
            )
        return session
    except SavedGameError:
        raise
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
        raise SavedGameError(f"unreadable saved game: {type(exc).__name__}: {exc}") from exc


__all__ = ["SavedGameError", "pack_session", "saved_deal_id", "unpack_session"]
