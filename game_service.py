"""Game service: sessions, move validation, coaching and persistence.

The client is never the source of truth: every move is revalidated against
the server state, then auto-play and analysis are applied server-side.

The game in progress is saved in the database after each change and when the
program closes, so that it can be resumed at the next launch. A deal that was
won leaves the pool. ``reset_progress`` erases games, statistics and lessons.
"""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import config
from coach.analyzer import analyze
from coach.explainer import build_hint, explain_move, explain_solution
from coach.mistakes import detect_mistakes, same_move, solvability_alert
from coach.plan import build_plan
from coach.summary import build_summary
from db.repository import Database
from engine.rules import (
    IllegalMove,
    Move,
    apply_move,
    auto_play_safe,
    describe_move,
    legal_moves,
    transpose_moves,
)
from engine.state import State
from saved_game import SavedGameError, pack_session, saved_deal_id, unpack_session
from solver import SolveResult, solve
from solver.difficulty import LEVEL_DESCRIPTIONS, LEVEL_NAMES, state_with_freecells
from workers.deal_pool import DealPool

logger = logging.getLogger("freecell_coach.game")


class ApiError(Exception):
    """Business error intended for the API."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


@dataclass(slots=True)
class CachedSolution:
    """Solution known for a position; its moves are valid from ``start``."""

    moves: list[Move]
    start: State


@dataclass(slots=True)
class SessionSnapshot:
    """Snapshot needed for undo, redo and the last safe move.

    Lists are copied: an undo truncates the live history, and a redo must be
    able to rebuild it exactly.
    """

    state: State
    player_moves: list[dict[str, Any]]
    entries: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    hints: int
    full_hints: int
    elapsed: float

    def to_summary(self) -> dict[str, Any]:
        return {
            "state": self.state.to_dict(),
            "moves": len(self.player_moves),
            "hints": self.hints,
            "full_hints": self.full_hints,
            "elapsed": round(self.elapsed, 1),
        }


@dataclass(slots=True)
class GameSession:
    id: str
    db_game_id: int
    deal_row: dict[str, Any]
    initial_state: State
    state: State
    mode: str = "normal"
    no_net: bool = False
    auto_play: bool = True
    started_monotonic: float = field(default_factory=time.monotonic)
    history: list[SessionSnapshot] = field(default_factory=list)
    future: list[SessionSnapshot] = field(default_factory=list)
    player_moves: list[dict[str, Any]] = field(default_factory=list)
    entries: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    hints: int = 0
    full_hints: int = 0
    last_safe: SessionSnapshot | None = None
    safe_snapshots: dict[bytes, SessionSnapshot] = field(default_factory=dict)
    check: dict[str, Any] = field(default_factory=lambda: {"status": "idle"})
    solution_cache: dict[bytes, CachedSolution] = field(default_factory=dict)
    result: str | None = None
    proven_lost: bool = False
    summary: dict[str, Any] | None = None

    @property
    def elapsed(self) -> float:
        return max(0.0, time.monotonic() - self.started_monotonic)

    @property
    def ended(self) -> bool:
        return self.result is not None

    def snapshot(self) -> SessionSnapshot:
        return SessionSnapshot(
            state=self.state,
            player_moves=list(self.player_moves),
            entries=list(self.entries),
            errors=list(self.errors),
            hints=self.hints,
            full_hints=self.full_hints,
            elapsed=self.elapsed,
        )

    def restore(self, snapshot: SessionSnapshot) -> None:
        self.state = snapshot.state
        self.player_moves = list(snapshot.player_moves)
        self.entries = list(snapshot.entries)
        self.errors = list(snapshot.errors)
        self.hints = snapshot.hints
        self.full_hints = snapshot.full_hints
        self.check = {"status": "idle"}
        self.proven_lost = False

    @property
    def deal_level(self) -> int:
        return int(self.deal_row.get("level") or 1)

    @property
    def solution_length(self) -> int:
        return int(self.deal_row.get("solution_length") or 0)


class GameService:
    """Session manager and coaching orchestrator."""

    def __init__(self, database: Database, pool: DealPool, *, workers: int = 2) -> None:
        self.db = database
        self.pool = pool
        self.lock = threading.RLock()
        self.sessions: dict[str, GameSession] = {}
        self.executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="fc-check")

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def shutdown(self) -> None:
        with self.lock:
            for session in self.sessions.values():
                # Keeps the playing time since the last move.
                self._save(session)
        self.executor.shutdown(wait=False, cancel_futures=True)

    def get_session(self, session_id: str) -> GameSession:
        with self.lock:
            session = self.sessions.get(session_id)
            if session is None:
                raise ApiError("Game session not found.", 404)
            return session

    def state_payload(self, session_id: str, *, include_plan: bool = False) -> dict[str, Any]:
        """Payload for the current position (resume after a reload)."""
        session = self.get_session(session_id)
        with self.lock:
            return self._payload(session, include_plan=include_plan)

    # ------------------------------------------------------------------
    # Game in progress: save and resume
    # ------------------------------------------------------------------
    def _save(self, session: GameSession) -> None:
        """Save the game in progress. A failure never blocks the player."""
        if session.ended or self.sessions.get(session.id) is not session:
            return
        try:
            self.db.save_game(session.db_game_id, pack_session(session))
        except Exception:
            logger.exception("The game in progress could not be saved.")

    def current_game(self) -> dict[str, Any] | None:
        """Game to put on the board at launch or after a page reload.

        Returns None when there is no game in progress. An unusable save is
        set aside, and the player simply gets a new deal.
        """
        with self.lock:
            for active in self.sessions.values():
                if not active.ended:
                    return self._payload(active, include_plan=True)
            saved = self.db.load_saved_game()
            if saved is None:
                return None
            try:
                row = self.db.get_deal(saved_deal_id(saved["data"]))
                if row is None:
                    raise SavedGameError("its deal no longer exists")
                session = unpack_session(saved["data"], row)
                if session.db_game_id != saved["game_id"]:
                    raise SavedGameError("it belongs to another game")
            except SavedGameError as exc:
                logger.warning("Saved game ignored: %s", exc)
                self.db.discard_saved_game()
                return None
            self.sessions[session.id] = session
            if session.check.get("status") == "pending":
                self._schedule_check(session)
            logger.info("Game %s resumed after %s moves.", session.id, len(session.player_moves))
            return self._payload(session, include_plan=True, message="Game resumed.")

    def reset_progress(self, seed_path: Path | str) -> int:
        """Erase games, statistics, won deals, lessons progress and the save."""
        was_running = self.pool.running
        self.pool.stop()
        try:
            with self.lock:
                count = self.db.reset_progress(seed_path)
                self.sessions.clear()
                return count
        except RuntimeError as exc:
            raise ApiError(str(exc), 500) from exc
        finally:
            if was_running:
                self.pool.start()

    # ------------------------------------------------------------------
    # New game
    # ------------------------------------------------------------------
    def new_game(
        self,
        *,
        level: int = 1,
        source: str = "pool",
        number: int | None = None,
        seed: int | None = None,
        mode: str = "normal",
        no_net: bool | None = None,
        auto_play: bool | None = None,
        freecells: int | None = None,
        cells: int | None = None,
    ) -> dict[str, Any]:
        requested_cells = 4 if freecells is None and cells is None else (freecells if freecells is not None else cells)
        requested_cells = int(requested_cells)
        if not 0 <= requested_cells <= 4:
            raise ApiError("The number of free cells must be between 0 and 4.", 422)
        row, reason = self._choose_deal(level, source, number, seed, max_freecells=requested_cells)
        if row is None:
            status = 422 if reason and "unsolvable" in reason.lower() else 503
            raise ApiError(reason or "No deal available right now.", status)
        min_cells = 4 if row.get("min_freecells") is None else int(row["min_freecells"])
        if requested_cells < min_cells:
            raise ApiError(
                f"This deal needs at least {min_cells} free cell(s); "
                f"it is not offered with {requested_cells}.",
                422,
            )
        return self._start_from_row(
            row,
            requested_cells=requested_cells,
            mode=mode,
            no_net=no_net,
            auto_play=auto_play,
            message="New deal ready.",
        )

    def new_game_from_state(
        self,
        state: State,
        *,
        mode: str = "import",
        no_net: bool | None = None,
        auto_play: bool | None = None,
        allow_uncertain: bool = False,
    ) -> dict[str, Any]:
        """Start a free game from an imported position.

        The position must contain exactly 52 cards. A position proven
        unsolvable is refused. A position whose check exceeds the time limit
        first returns ``needs_confirmation=True``; after confirmation
        (``allow_uncertain=True``), the game starts with the "uncertain
        analysis" status and without point-of-no-return alerts while that
        status remains unknown.
        """
        total = (
            sum(len(column) for column in state.columns)
            + sum(1 for card in state.freecells if card is not None)
            + state.foundation_total
        )
        if total != 52:
            raise ApiError(
                f"Incomplete position: {total} cards instead of 52. "
                "Import a complete position (board + foundations).",
                422,
            )
        result = solve(state, time_limit=config.SOLVER_TIME_LIMIT)
        if result.verdict == "unsolvable_proven":
            raise ApiError("This position has been proven unsolvable; it cannot be played.", 422)
        uncertain = result.verdict == "unknown_timeout"
        if uncertain and not allow_uncertain:
            return {
                "needs_confirmation": True,
                "verdict": result.verdict,
                "message": (
                    "The solvability of this position could not be proven within the time limit. "
                    "This is not proof of unsolvability. You can play anyway, "
                    "but the coach will not be able to confirm positions while the analysis "
                    "remains uncertain."
                ),
                "position_code": state.position_code(),
                "state": state.to_dict(),
                "detail": "unknown_timeout",
            }
        cells = state.freecell_capacity
        position_digest = hashlib.sha256(state.canonical_key()).hexdigest()[:24]
        seed = f"import:{position_digest}"
        difficulty = {
            "level": 3,
            "label": "Imported (uncertain)" if uncertain else "Imported",
            "description": (
                "Imported position, solvability not proven within the time limit."
                if uncertain
                else "Imported position, verified by the solver."
            ),
            "score": 0.0,
            "min_freecells": cells,
            "solution_length": len(result.solution),
            "rationale": [
                "Imported free position",
                "Uncertain solvability (solver time limit exceeded)"
                if uncertain
                else f"{result.stats.expanded} states explored",
            ],
            "solvable": not uncertain,
            "uncertain": uncertain,
            "message": result.message,
        }
        solver_stats = {
            "solve": result.stats.to_dict(),
            "difficulty": difficulty,
            "imported": True,
            "uncertain_import": uncertain,
        }
        solution_json = json.dumps(
            [move.to_dict() for move in result.solution], ensure_ascii=False
        )
        deal_id = self.db.save_deal(
            source="random",
            number=None,
            seed=seed,
            level=3,
            difficulty_score=0.0,
            min_freecells=cells,
            initial_state=state.to_text(),
            solution=solution_json,
            solver_stats=json.dumps(solver_stats, ensure_ascii=False),
            solution_length=len(result.solution),
            in_pool=False,
        )
        row = self.db.get_deal(deal_id)
        if row is None:
            raise ApiError("Could not save the imported position.", 500)
        return self._start_from_row(
            row,
            requested_cells=cells,
            mode=mode,
            no_net=no_net,
            auto_play=auto_play,
            message="Imported position ready.",
            solvability_verified=not uncertain,
        )

    def _start_from_row(
        self,
        row: dict[str, Any],
        *,
        requested_cells: int,
        mode: str,
        no_net: bool | None,
        auto_play: bool | None,
        message: str,
        solvability_verified: bool = True,
    ) -> dict[str, Any]:
        with self.lock:
            # Single-user local application: a new deal cleanly abandons the
            # previous game if it was left open.
            for active in list(self.sessions.values()):
                if not active.ended:
                    self._finish(active, "lost" if active.proven_lost else "abandoned")

        base_initial = State.from_text(row["initial_state"])
        initial = (
            base_initial
            if requested_cells == base_initial.freecell_capacity
            else state_with_freecells(base_initial, requested_cells)
        )
        if initial is None:
            raise ApiError("This position cannot be reduced to this variant.", 422)
        use_auto = config.AUTO_PLAY_DEFAULT if auto_play is None else auto_play
        current = initial
        auto_start: list[Move] = []
        if use_auto:
            current, auto_start = auto_play_safe(initial)
        effective_mode = "variant" if requested_cells != 4 and mode == "normal" else mode

        db_game_id = self.db.start_game(
            int(row["id"]), level=int(row.get("level") or 1), mode=effective_mode
        )
        self.db.mark_deal_used(int(row["id"]))
        effective_no_net = (mode == "no_net") if no_net is None else no_net
        session = GameSession(
            id=secrets.token_urlsafe(12),
            db_game_id=db_game_id,
            deal_row=row,
            initial_state=initial,
            state=current,
            mode=effective_mode,
            no_net=effective_no_net,
            auto_play=use_auto,
        )
        # The initial position is proven solvable, except for uncertain imports.
        initial_snapshot = session.snapshot()
        if solvability_verified:
            session.last_safe = initial_snapshot
            session.safe_snapshots[current.canonical_key()] = initial_snapshot
        else:
            session.last_safe = None
        stored_solution_usable = requested_cells == base_initial.freecell_capacity
        if stored_solution_usable and not auto_start:
            stored = self._stored_solution(row)
            if stored:
                session.solution_cache[current.canonical_key()] = CachedSolution(stored, current)
        elif stored_solution_usable:
            # If the initial auto-play only removed leading moves from the
            # stored solution, it can be reused.
            stored = self._stored_solution(row)
            if stored and len(stored) >= len(auto_start) and all(
                stored[index].source == move.source
                and stored[index].source_index == move.source_index
                and stored[index].dest == move.dest
                and stored[index].dest_index == move.dest_index
                and stored[index].count == move.count
                for index, move in enumerate(auto_start)
            ):
                session.solution_cache[current.canonical_key()] = CachedSolution(
                    stored[len(auto_start) :], current
                )
        if session.no_net:
            session.check = {"status": "skipped", "message": "Mode sans filet.", "verdict": None}
        elif solvability_verified:
            session.check = {
                "status": "solved",
                "verdict": "solvable",
                "message": "Initial position verified by the solver.",
                "solution_length": session.solution_length,
                "stats": {},
                "alert": None,
            }
        else:
            unknown_result = SolveResult(
                status="timeout",
                message="Solvability not proven within the time limit.",
            )
            session.check = {
                "status": "timeout",
                "verdict": "unknown_timeout",
                "certain": False,
                "message": unknown_result.message,
                "solution_length": 0,
                "stats": {},
                "alert": solvability_alert(unknown_result),
                "latency_ms": None,
                "last_safe_available": False,
            }
        if session.state.is_won:
            self._finish(session, "won")

        with self.lock:
            self.sessions[session.id] = session
            self._trim_sessions()
            self._save(session)
        # If the initial auto-play changed the position and no solution is
        # cached, prepare the solution in the background so the first hint is
        # instant. Do not immediately re-run the solver on an uncertain import:
        # the user explicitly chose to play without a verdict.
        if (
            solvability_verified
            and not session.no_net
            and not session.ended
            and session.state.canonical_key() not in session.solution_cache
        ):
            self._schedule_check(session)
        return self._payload(
            session,
            include_plan=True,
            auto_moves=self._describe_auto_moves(initial, auto_start),
            alerts=[],
            message=message,
        )

    def _choose_deal(
        self,
        level: int,
        source: str,
        number: int | None,
        seed: int | None,
        *,
        max_freecells: int | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        if source == "ms":
            if number is None:
                return None, "Missing Microsoft deal number."
            return self.pool.get_ms_deal(int(number))
        if source == "random":
            return self.pool.get_random_deal(seed)
        row = self.pool.get_deal(max(1, min(5, int(level))), max_freecells=max_freecells)
        if row is None:
            return None, "The deal pool is filling up: try again in a moment."
        return row, None

    # ------------------------------------------------------------------
    # Player moves
    # ------------------------------------------------------------------
    def play_move(self, session_id: str, move_data: dict[str, Any]) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("This game is over.", 409)
            before = session.state
            try:
                move = Move.from_dict(move_data)
                after_base = apply_move(before, move)
            except (IllegalMove, KeyError, TypeError, ValueError) as exc:
                message = getattr(exc, "message", str(exc))
                raise ApiError(f"Illegal move: {message}", 422) from exc

            auto_moves: list[Move] = []
            after = after_base
            if session.auto_play:
                after, auto_moves = auto_play_safe(after_base)

            previous = session.player_moves[-1]["move"] if session.player_moves else None
            previous_move = Move.from_dict(previous) if previous else None
            solution = self._known_solution(session, before)
            expected_move = solution[0] if solution else None
            follows_solution = (
                expected_move is not None and same_move(before, move, expected_move)
            )
            # The rest of the solution, valid from the position after the move.
            rest = (
                transpose_moves(solution[1:], apply_move(before, expected_move), after_base)
                if follows_solution
                else []
            )
            alerts = detect_mistakes(
                before,
                move,
                after,
                previous_move=previous_move,
                expected_move=expected_move,
                no_net=session.no_net,
            )
            explanation = explain_move(
                before,
                move,
                after_base,
                index=len(session.player_moves),
                following_moves=rest[:5],
                auto=False,
            )
            for alert in alerts:
                alert["move_n"] = len(session.player_moves) + 1

            snapshot = session.snapshot()
            session.history.append(snapshot)
            session.future.clear()
            session.state = after
            entry = {
                "n": len(session.player_moves) + 1,
                "move": describe_move(before, move),
                "labels": explanation.labels,
                "title": explanation.title,
                "text": explanation.text,
                "description": describe_move(before, move).get("label"),
                "is_error": bool(alerts),
                "error_type": alerts[0]["type"] if alerts else None,
                "severity": _max_severity(alerts),
                "error_text": alerts[0]["text"] if alerts else None,
            }
            session.player_moves.append(
                {
                    "n": entry["n"],
                    "move": move.to_dict(),
                    "labels": explanation.labels,
                    "text": explanation.text,
                }
            )
            session.entries.append(entry)
            session.errors.extend(alerts)
            # If the player follows the cached solution exactly, keep the rest
            # of that solution for the next position. This makes subsequent
            # hints instant and avoids a redundant check.
            if rest and not auto_moves:
                session.solution_cache.setdefault(
                    after.canonical_key(), CachedSolution(rest, after)
                )
            won = session.state.is_won
            if won:
                self._finish(session, "won")
            elif not session.no_net:
                self._schedule_check(session)
            else:
                session.check = {"status": "skipped", "message": "Mode sans filet.", "verdict": None}
            self._save(session)

            auto_descriptions = self._describe_auto_moves(after_base, auto_moves)
            return self._payload(
                session,
                include_plan=True,
                last_move=explanation.to_dict(),
                auto_moves=auto_descriptions,
                alerts=alerts,
                message="Move played.",
                won=won,
            )

    @staticmethod
    def _known_solution(session: GameSession, state: State) -> list[Move] | None:
        """Solution already known for a position, valid from that very position."""
        cached = session.solution_cache.get(state.canonical_key())
        if cached is None:
            return None
        return transpose_moves(cached.moves, cached.start, state)

    @staticmethod
    def _visible_legal_moves(state: State) -> list[Move]:
        """Moves offered to the interface, with a single empty-cell target.

        Free cells are interchangeable; offering a single destination keeps
        indices stable and simplifies drag and drop.
        """
        moves = legal_moves(state)
        first_empty = state.empty_freecells[0] if state.empty_freecells else None
        return [
            move
            for move in moves
            if move.dest != "freecell" or (first_empty is not None and move.dest_index == first_empty)
        ]

    @staticmethod
    def _describe_auto_moves(start: State, moves: list[Move]) -> list[dict[str, Any]]:
        current = start
        descriptions: list[dict[str, Any]] = []
        for move in moves:
            after = apply_move(current, move)
            explanation = explain_move(current, move, after, auto=True)
            data = describe_move(current, move)
            data["explanation"] = explanation.to_dict()
            descriptions.append(data)
            current = after
        return descriptions

    # ------------------------------------------------------------------
    # Analysis, hints, solution
    # ------------------------------------------------------------------
    def analyze_game(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            state = session.state
            plan = build_plan(state)
            report = analyze(state)
            legal = [describe_move(state, move) for move in self._visible_legal_moves(state)]
            return {
                "game_id": session.id,
                "state": state.to_dict(),
                "plan": plan,
                "analysis": report.to_dict(),
                "legal_moves": legal,
                "check": dict(session.check),
            }

    def hint(self, session_id: str, level: str = "medium") -> dict[str, Any]:
        started = time.monotonic()
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("This game is over.", 409)
            state = session.state
            key = state.canonical_key()
            moves = self._known_solution(session, state)
            cache_hit = moves is not None
        if level not in ("light", "medium", "full"):
            raise ApiError("Unknown hint level.", 422)

        result: SolveResult | None = None
        if moves is None:
            result = solve(state, time_limit=config.HINT_TIME_LIMIT)
            if result.status == "solved":
                moves = transpose_moves(result.solution, state.compact_freecells(), state)
                with self.lock:
                    if session.state.canonical_key() == key:
                        session.solution_cache[key] = CachedSolution(moves, state)
            else:
                with self.lock:
                    alert = solvability_alert(result, no_net=session.no_net)
                latency_ms = round((time.monotonic() - started) * 1000, 1)
                logger.info(
                    "hint game=%s level=%s cache=miss verdict=%s latency=%.1fms",
                    session.id,
                    level,
                    result.verdict,
                    latency_ms,
                )
                return {
                    "available": False,
                    "level": level,
                    "text": result.message or "No solution found within the time limit.",
                    "alert": alert,
                    "verdict": result.verdict,
                    "latency_ms": latency_ms,
                    "cache_hit": False,
                    "check": dict(session.check),
                }
        with self.lock:
            if session.state.canonical_key() != key:
                raise ApiError("The position changed while searching for a hint.", 409)
            hint = build_hint(state, moves, level)
            session.hints += 1
            if level == "full":
                session.full_hints += 1
            self._save(session)
            latency_ms = round((time.monotonic() - started) * 1000, 1)
            hint["check"] = dict(session.check)
            hint["hints_used"] = session.hints
            hint["latency_ms"] = latency_ms
            hint["cache_hit"] = cache_hit
            hint["verdict"] = "solvable"
            logger.info(
                "hint game=%s level=%s cache=%s latency=%.1fms",
                session.id,
                level,
                "hit" if cache_hit else "miss",
                latency_ms,
            )
            return hint

    def solution(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            state = session.state
            key = state.canonical_key()
            moves = self._known_solution(session, state)
        source = "cache"
        if moves is None:
            result = solve(state, time_limit=config.HINT_TIME_LIMIT)
            if result.status != "solved":
                return {
                    "available": False,
                    "status": result.status,
                    "text": result.message,
                    "alert": solvability_alert(result, no_net=session.no_net),
                }
            moves = transpose_moves(result.solution, state.compact_freecells(), state)
            source = "solver"
            with self.lock:
                if session.state.canonical_key() == key:
                    session.solution_cache[key] = CachedSolution(moves, state)
        steps = explain_solution(state, moves, include_states=True)
        return {
            "available": True,
            "status": "solved",
            "source": source,
            "count": len(steps),
            "steps": steps,
            "state": state.to_dict(),
        }

    def deal_solution(self, deal_id: int) -> dict[str, Any]:
        row = self.db.get_deal(deal_id)
        if row is None:
            raise ApiError("Deal not found.", 404)
        state = State.from_text(row["initial_state"])
        moves = self._stored_solution(row)
        if not moves:
            return {"available": False, "text": "No solution stored for this deal."}
        steps = explain_solution(state, moves, include_states=False)
        return {
            "available": True,
            "deal_id": deal_id,
            "level": row.get("level"),
            "count": len(steps),
            "steps": steps,
            "state": state.to_dict(),
        }

    # ------------------------------------------------------------------
    # Undo / redo / restart / last safe move
    # ------------------------------------------------------------------
    def undo(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("Cannot undo a finished game.", 409)
            if not session.history:
                return self._payload(session, message="No move to undo.")
            session.future.append(session.snapshot())
            snapshot = session.history.pop()
            session.restore(snapshot)
            session.last_safe = session.safe_snapshots.get(session.state.canonical_key())
            self._save(session)
            return self._payload(session, message="Move undone.", include_plan=True)

    def redo(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("Cannot redo in a finished game.", 409)
            if not session.future:
                return self._payload(session, message="No move to redo.")
            session.history.append(session.snapshot())
            snapshot = session.future.pop()
            session.restore(snapshot)
            session.last_safe = session.safe_snapshots.get(session.state.canonical_key())
            if not session.no_net:
                self._schedule_check(session)
            self._save(session)
            return self._payload(session, message="Move redone.", include_plan=True)

    def restart(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("This game is over. Start a new deal.", 409)
            current = session.initial_state
            auto_start: list[Move] = []
            if session.auto_play:
                current, auto_start = auto_play_safe(current)
            session.state = current
            session.history.clear()
            session.future.clear()
            session.player_moves.clear()
            session.entries.clear()
            session.errors.clear()
            session.hints = 0
            session.full_hints = 0
            session.started_monotonic = time.monotonic()
            session.check = {"status": "idle"}
            session.proven_lost = False
            session.result = None
            session.summary = None
            session.solution_cache.clear()
            stored = self._stored_solution(session.deal_row)
            if stored and session.state.freecell_capacity == 4:
                if not auto_start:
                    session.solution_cache[current.canonical_key()] = CachedSolution(stored, current)
                elif len(stored) >= len(auto_start) and all(
                    stored[index].source == move.source
                    and stored[index].source_index == move.source_index
                    and stored[index].dest == move.dest
                    and stored[index].dest_index == move.dest_index
                    and stored[index].count == move.count
                    for index, move in enumerate(auto_start)
                ):
                    session.solution_cache[current.canonical_key()] = CachedSolution(
                        stored[len(auto_start) :], current
                    )
            initial_snapshot = session.snapshot()
            session.last_safe = initial_snapshot
            session.safe_snapshots = {session.state.canonical_key(): initial_snapshot}
            if session.no_net:
                session.check = {"status": "skipped", "message": "Mode sans filet.", "verdict": None}
            else:
                session.check = {
                    "status": "solved",
                    "verdict": "solvable",
                    "message": "Initial position verified by the solver.",
                    "solution_length": session.solution_length,
                    "stats": {},
                    "alert": None,
                }
            self._save(session)
            return self._payload(
                session,
                include_plan=True,
                auto_moves=self._describe_auto_moves(session.initial_state, auto_start),
                message="Deal restarted.",
            )

    def last_safe(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("This game is over.", 409)
            if session.last_safe is None:
                raise ApiError("No safe move recorded.", 409)
            if session.last_safe.state == session.state:
                return self._payload(session, message="You are already on the last safe move.")
            session.future.append(session.snapshot())
            snapshot = session.last_safe
            session.restore(snapshot)
            session.last_safe = session.safe_snapshots.get(session.state.canonical_key())
            session.check = {
                "status": "solved",
                "verdict": "solvable",
                "message": "Last safe move verified.",
                "solution_length": session.solution_length,
                "stats": {},
                "alert": None,
            }
            self._save(session)
            return self._payload(
                session,
                include_plan=True,
                message="Back to the last safe move.",
            )

    def abandon(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                return self._payload(session)
            self._finish(session, "lost" if session.proven_lost else "abandoned")
            return self._payload(session, message="Game abandoned.")

    # ------------------------------------------------------------------
    # Solvability check
    # ------------------------------------------------------------------
    def check_status(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            data = dict(session.check)
            data["game_id"] = session.id
            data["state_key"] = session.state.canonical_hash()
            data["verdict"] = data.get("verdict") or (
                "unknown_timeout" if data.get("status") in ("timeout", "limit", "error") else None
            )
            data["proven_lost"] = session.proven_lost
            data["last_safe_available"] = bool(
                session.last_safe and session.last_safe.state != session.state
            )
            if data.get("status") == "pending":
                data["elapsed"] = round(time.monotonic() - float(data.get("started", time.monotonic())), 2)
            return data

    def _schedule_check(self, session: GameSession) -> None:
        if session.no_net or session.ended:
            return
        key = session.state.canonical_key()
        session.check = {
            "status": "pending",
            "key": key.hex() if isinstance(key, bytes) else str(key),
            "started": time.monotonic(),
        }
        state = session.state
        self.executor.submit(self._run_check, session.id, state, key)

    def _run_check(self, session_id: str, state: State, key: bytes) -> None:
        # If the player already made another move, the check has become
        # pointless: drop it before starting a subprocess.
        with self.lock:
            session = self.sessions.get(session_id)
            if session is None or session.ended or session.state.canonical_key() != key:
                return
        started = time.monotonic()
        try:
            result = solve(state, time_limit=config.CHECK_TIME_LIMIT)
        except Exception as exc:  # pragma: no cover - garde-fou
            logger.exception("Error during the solvability check")
            with self.lock:
                session = self.sessions.get(session_id)
                if session:
                    session.check = {
                        "status": "error",
                        "verdict": "unknown_timeout",
                        "message": str(exc),
                        "alert": None,
                    }
            return
        latency_ms = round((time.monotonic() - started) * 1000, 1)
        with self.lock:
            session = self.sessions.get(session_id)
            if session is None or session.ended:
                return
            current_key = session.state.canonical_key()
            alert = solvability_alert(result, no_net=session.no_net)
            payload = {
                "status": result.status,
                "verdict": result.verdict,
                "certain": result.certain,
                "message": result.message,
                "solution_length": len(result.solution),
                "stats": result.stats.to_dict(),
                "latency_ms": latency_ms,
                "alert": alert,
            }
            logger.info(
                "check game=%s verdict=%s latency=%.1fms expanded=%s",
                session.id,
                result.verdict,
                latency_ms,
                result.stats.expanded,
            )
            if result.status == "solved":
                session.solution_cache[key] = CachedSolution(
                    result.solution, state.compact_freecells()
                )
                if current_key == key:
                    safe_snapshot = session.snapshot()
                    session.last_safe = safe_snapshot
                    session.safe_snapshots[key] = safe_snapshot
            elif result.status == "unsolvable" and current_key == key:
                if not session.proven_lost:
                    session.proven_lost = True
                    if alert is not None:
                        session.errors.append(
                            {
                                **alert,
                                "move_n": len(session.player_moves),
                            }
                        )
                        if session.entries:
                            entry = dict(session.entries[-1])
                            entry.update(
                                is_error=True,
                                error_type="POINT_OF_NO_RETURN",
                                severity="danger",
                                error_text=alert.get("text", ""),
                            )
                            session.entries[-1] = entry
            elif result.status in ("timeout", "limit") and current_key == key:
                logger.warning(
                    "Inconclusive solvability check for %s: %s (%.2fs).",
                    session.id,
                    result.status,
                    result.stats.elapsed,
                )
            if current_key == key:
                session.check = payload
                self._save(session)
            # A stale result is still useful for the cache, but must not
            # overwrite the check state of the current position.

    # ------------------------------------------------------------------
    # Finalization and payload
    # ------------------------------------------------------------------
    def _finish(self, session: GameSession, result: str) -> None:
        if session.ended:
            return
        elapsed = session.elapsed
        summary = build_summary(
            won=result == "won",
            moves=len(session.player_moves),
            solution_length=session.solution_length,
            elapsed=elapsed,
            hints=session.hints,
            full_hints=session.full_hints,
            errors=session.errors,
            entries=session.entries,
            level=session.deal_level,
            proven_lost=session.proven_lost or result == "lost",
        )
        self.db.finish_game(
            session.db_game_id,
            result=result,
            moves_count=len(session.player_moves),
            time_seconds=elapsed,
            hints=session.hints,
            full_hints=session.full_hints,
            errors=len(session.errors),
            summary=summary,
        )
        self.db.replace_moves(session.db_game_id, session.entries)
        suggested = self.db.suggested_level()
        self.db.set_game_suggestion(session.db_game_id, suggested)
        summary["suggested_level"] = suggested
        session.result = result
        session.summary = summary
        session.check = {"status": "finished"}
        logger.info(
            "Game %s finished (%s) in %s moves, %s hints, %s errors.",
            session.id,
            result,
            len(session.player_moves),
            session.hints,
            len(session.errors),
        )

    def _payload(
        self,
        session: GameSession,
        *,
        include_plan: bool = False,
        last_move: dict[str, Any] | None = None,
        auto_moves: list[Any] | None = None,
        alerts: list[dict[str, Any]] | None = None,
        message: str = "",
        won: bool | None = None,
    ) -> dict[str, Any]:
        state = session.state
        legal = [describe_move(state, move) for move in self._visible_legal_moves(state)]
        payload: dict[str, Any] = {
            "game_id": session.id,
            "deal": self._deal_meta(session.deal_row, session),
            "state": state.to_dict(),
            "legal_moves": legal,
            "moves": len(session.player_moves),
            "hints": session.hints,
            "full_hints": session.full_hints,
            "errors": len(session.errors),
            "elapsed": round(session.elapsed, 1),
            "mode": session.mode,
            "no_net": session.no_net,
            "auto_play": session.auto_play,
            "can_undo": bool(session.history) and not session.ended,
            "can_redo": bool(session.future) and not session.ended,
            "last_safe_available": bool(
                session.last_safe and session.last_safe.state != state
            ),
            "check": dict(session.check),
            "finished": session.result,
            "message": message,
            "proven_lost": session.proven_lost,
            "journal": session.entries,
        }
        if last_move is not None:
            payload["last_move"] = last_move
        if auto_moves:
            payload["auto_moves"] = auto_moves
        if alerts is not None:
            payload["alerts"] = alerts
        if include_plan:
            plan = build_plan(state)
            payload["plan"] = plan
            payload["analysis"] = plan["analysis"]
        if session.ended and session.summary is not None:
            payload["summary"] = session.summary
        if won is not None:
            payload["won"] = won
        return payload

    def _deal_meta(self, row: dict[str, Any], session: GameSession) -> dict[str, Any]:
        stats: dict[str, Any] = {}
        try:
            stats = json.loads(row.get("solver_stats") or "{}")
        except json.JSONDecodeError:
            stats = {}
        difficulty = stats.get("difficulty") or {}
        imported = row.get("source") == "random" and str(row.get("seed") or "").startswith("import:")
        uncertain_import = bool(stats.get("uncertain_import") or difficulty.get("uncertain"))
        if imported:
            label = "Imported position (uncertain solvability)" if uncertain_import else "Imported position"
            source_label = "Imported"
        elif row.get("source") == "ms":
            label = f"Microsoft deal #{row.get('number')}"
            source_label = "Microsoft"
        else:
            label = f"Random deal (seed {row.get('seed')})"
            source_label = "Random"
        # Deals stored by an older version carry texts written by that version, some
        # in French: always show the current ones.
        level = min(5, max(1, int(row.get("level") or 1)))
        if imported:
            difficulty = {
                **difficulty,
                "label": "Imported (uncertain)" if uncertain_import else "Imported",
                "description": (
                    "Imported position, solvability not proven within the time limit."
                    if uncertain_import
                    else "Imported position, verified by the solver."
                ),
            }
        else:
            difficulty = {
                **difficulty,
                "label": LEVEL_NAMES[level],
                "description": LEVEL_DESCRIPTIONS[level],
            }
        # Not displayed, and possibly in the language of the older version.
        difficulty.pop("rationale", None)
        difficulty.pop("message", None)
        cells = session.state.freecell_capacity
        return {
            "id": row.get("id"),
            "source": row.get("source"),
            "source_label": source_label,
            "imported": imported,
            "uncertain_import": uncertain_import,
            "number": row.get("number"),
            "seed": row.get("seed"),
            "label": label,
            "level": int(row.get("level") or 1),
            "difficulty_score": row.get("difficulty_score"),
            "min_freecells": row.get("min_freecells"),
            "solution_length": None if uncertain_import else (row.get("solution_length") if (cells == 4 or imported) else None),
            "freecells_count": cells,
            "variant": cells != 4,
            "difficulty": difficulty,
        }

    @staticmethod
    def _stored_solution(row: dict[str, Any]) -> list[Move]:
        try:
            data = json.loads(row.get("solution") or "[]")
            return [Move.from_dict(item) for item in data]
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return []

    def _trim_sessions(self) -> None:
        if len(self.sessions) <= 40:
            return
        ended = sorted(
            (session for session in self.sessions.values() if session.ended),
            key=lambda session: session.started_monotonic,
        )
        while len(self.sessions) > 40 and ended:
            victim = ended.pop(0)
            self.sessions.pop(victim.id, None)


def _max_severity(alerts: list[dict[str, Any]]) -> str | None:
    order = {"info": 1, "warning": 2, "danger": 3}
    if not alerts:
        return None
    return max(alerts, key=lambda alert: order.get(alert.get("severity", "info"), 0)).get("severity")


__all__ = ["ApiError", "GameService", "GameSession", "SessionSnapshot"]
