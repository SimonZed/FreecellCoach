"""Service de jeu : sessions, validation des coups, coach et persistance.

Le client n'est jamais la source de vérité : chaque coup est revalidé contre
l'état serveur, puis l'auto-play et les analyses sont appliqués côté serveur.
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
)
from engine.state import State
from solver import SolveResult, solve
from solver.difficulty import state_with_freecells
from workers.deal_pool import DealPool

logger = logging.getLogger("freecell_coach.game")


class ApiError(Exception):
    """Erreur métier destinée à l'API."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


@dataclass(slots=True)
class CachedSolution:
    moves: list[Move]
    status: str = "solved"
    message: str = ""
    saved_at: float = field(default_factory=time.monotonic)


@dataclass(slots=True)
class SessionSnapshot:
    """Instantané nécessaire à l'annulation, au rétablissement et au dernier coup sûr.

    Les listes sont copiées : un undo tronque l'historique vivant, et un redo
    doit pouvoir le reconstruire à l'identique.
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
    """Gestionnaire de sessions et orchestrateur pédagogique."""

    def __init__(self, database: Database, pool: DealPool, *, workers: int = 2) -> None:
        self.db = database
        self.pool = pool
        self.lock = threading.RLock()
        self.sessions: dict[str, GameSession] = {}
        self.executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="fc-check")

    # ------------------------------------------------------------------
    # Cycle de vie
    # ------------------------------------------------------------------
    def shutdown(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=True)

    def get_session(self, session_id: str) -> GameSession:
        with self.lock:
            session = self.sessions.get(session_id)
            if session is None:
                raise ApiError("Session de jeu introuvable.", 404)
            return session

    def state_payload(self, session_id: str, *, include_plan: bool = False) -> dict[str, Any]:
        """Charge utile de la position courante (reprise après rechargement)."""
        session = self.get_session(session_id)
        with self.lock:
            return self._payload(session, include_plan=include_plan)

    # ------------------------------------------------------------------
    # Nouvelle partie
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
            raise ApiError("Le nombre de cellules libres doit être compris entre 0 et 4.", 422)
        row, reason = self._choose_deal(level, source, number, seed, max_freecells=requested_cells)
        if row is None:
            status = 422 if reason and "insoluble" in reason.lower() else 503
            raise ApiError(reason or "Aucune donne disponible pour le moment.", status)
        min_cells = 4 if row.get("min_freecells") is None else int(row["min_freecells"])
        if requested_cells < min_cells:
            raise ApiError(
                f"Cette donne nécessite au moins {min_cells} cellule(s) libre(s) ; "
                f"elle n'est pas proposée avec {requested_cells}.",
                422,
            )
        return self._start_from_row(
            row,
            requested_cells=requested_cells,
            mode=mode,
            no_net=no_net,
            auto_play=auto_play,
            message="Nouvelle donne prête.",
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
        """Lance une partie libre depuis une position importée.

        La position doit contenir exactement les 52 cartes. Une position
        prouvée insoluble est refusée. Une position dont la vérification
        dépasse le délai renvoie d'abord ``needs_confirmation=True`` ; après
        confirmation (``allow_uncertain=True``), la partie démarre avec le
        statut « analyse incertaine » et sans alerte de point de non-retour
        tant que ce statut reste inconnu.
        """
        total = (
            sum(len(column) for column in state.columns)
            + sum(1 for card in state.freecells if card is not None)
            + state.foundation_total
        )
        if total != 52:
            raise ApiError(
                f"Position incomplète : {total} cartes au lieu de 52. "
                "Importez une position complète (plateau + fondations).",
                422,
            )
        result = solve(state, time_limit=config.SOLVER_TIME_LIMIT)
        if result.verdict == "unsolvable_proven":
            raise ApiError("Cette position a été prouvée insoluble ; elle ne peut pas être jouée.", 422)
        uncertain = result.verdict == "unknown_timeout"
        if uncertain and not allow_uncertain:
            return {
                "needs_confirmation": True,
                "verdict": result.verdict,
                "message": (
                    "La solvabilité de cette position n'a pas pu être prouvée dans le délai. "
                    "Ce n'est pas une preuve d'insolubilité. Vous pouvez jouer quand même, "
                    "mais le coach ne pourra pas confirmer les positions tant que l'analyse "
                    "restera incertaine."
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
            "label": "Importée (incertaine)" if uncertain else "Importée",
            "description": (
                "Position importée, solvabilité non prouvée dans le délai."
                if uncertain
                else "Position importée, vérifiée par le solveur."
            ),
            "score": 0.0,
            "min_freecells": cells,
            "solution_length": len(result.solution),
            "rationale": [
                "Position libre importée",
                "Solvabilité incertaine (délai solveur dépassé)"
                if uncertain
                else f"{result.stats.expanded} états explorés",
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
            raise ApiError("Impossible d'enregistrer la position importée.", 500)
        return self._start_from_row(
            row,
            requested_cells=cells,
            mode=mode,
            no_net=no_net,
            auto_play=auto_play,
            message="Position importée prête.",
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
            # Application locale mono-utilisateur : une nouvelle donne
            # abandonne proprement la partie précédente restée ouverte.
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
            raise ApiError("Cette position ne peut pas être réduite à cette variante.", 422)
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
        # La position initiale est prouvée soluble, sauf import incertain.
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
                session.solution_cache[current.canonical_key()] = CachedSolution(stored)
        elif stored_solution_usable:
            # Si l'auto-play initial n'a fait que retirer des coups de tête de
            # la solution stockée, on peut la réutiliser.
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
                    stored[len(auto_start) :]
                )
        if session.no_net:
            session.check = {"status": "skipped", "message": "Mode sans filet.", "verdict": None}
        elif solvability_verified:
            session.check = {
                "status": "solved",
                "verdict": "solvable",
                "message": "Position initiale vérifiée par le solveur.",
                "solution_length": session.solution_length,
                "stats": {},
                "alert": None,
            }
        else:
            unknown_result = SolveResult(
                status="timeout",
                message="Solvabilité non prouvée dans le délai imparti.",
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
        # Si l'auto-play initial a changé la position et qu'aucune solution
        # n'est en cache, on prépare la solution en fond pour que le premier
        # indice soit instantané. On ne relance pas immédiatement le solveur
        # sur un import incertain : l'utilisateur a explicitement choisi de
        # jouer sans verdict.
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
                return None, "Numéro de donne Microsoft manquant."
            return self.pool.get_ms_deal(int(number))
        if source == "random":
            return self.pool.get_random_deal(seed)
        row = self.pool.get_deal(max(1, min(5, int(level))), max_freecells=max_freecells)
        if row is None:
            return None, "Le réservoir se remplit : réessayez dans quelques instants."
        return row, None

    # ------------------------------------------------------------------
    # Coups du joueur
    # ------------------------------------------------------------------
    def play_move(self, session_id: str, move_data: dict[str, Any]) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("Cette partie est terminée.", 409)
            before = session.state
            try:
                move = Move.from_dict(move_data)
                after_base = apply_move(before, move)
            except (IllegalMove, KeyError, TypeError, ValueError) as exc:
                message = getattr(exc, "message", str(exc))
                raise ApiError(f"Coup illégal : {message}", 422) from exc

            auto_moves: list[Move] = []
            after = after_base
            if session.auto_play:
                after, auto_moves = auto_play_safe(after_base)

            previous = session.player_moves[-1]["move"] if session.player_moves else None
            previous_move = Move.from_dict(previous) if previous else None
            before_key = before.canonical_key()
            cached_solution = session.solution_cache.get(before_key)
            expected_move = (
                self._adapt_freecell_move(before, cached_solution.moves[0])
                if cached_solution and cached_solution.moves
                else None
            )
            follows_solution = (
                expected_move is not None and same_move(before, move, expected_move)
            )
            following_moves = (
                list(cached_solution.moves[1:6])
                if follows_solution and cached_solution is not None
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
                following_moves=following_moves,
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
            # Si le joueur suit exactement la solution mise en cache, on garde
            # la fin de cette solution pour la position suivante. Cela rend les
            # indices suivants instantanés et évite une vérification inutile.
            if (
                cached_solution is not None
                and expected_move is not None
                and not auto_moves
                and move == expected_move
                and len(cached_solution.moves) > 1
            ):
                after_key = after.canonical_key()
                if after_key not in session.solution_cache:
                    session.solution_cache[after_key] = CachedSolution(
                        list(cached_solution.moves[1:]),
                        cached_solution.status,
                        cached_solution.message,
                    )
            won = session.state.is_won
            if won:
                self._finish(session, "won")
            elif not session.no_net:
                self._schedule_check(session)
            else:
                session.check = {"status": "skipped", "message": "Mode sans filet.", "verdict": None}

            auto_descriptions = self._describe_auto_moves(after_base, auto_moves)
            return self._payload(
                session,
                include_plan=True,
                last_move=explanation.to_dict(),
                auto_moves=auto_descriptions,
                alerts=alerts,
                message="Coup joué.",
                won=won,
            )

    @staticmethod
    def _adapt_freecell_move(state: State, move: Move) -> Move:
        """Adapte les indices d'un coup de solveur aux cellules réelles.

        Le solveur travaille sur une copie compactée des cellules libres.
        Quand la session a des trous (par exemple après une montée
        automatique depuis une cellule), le premier coup d'un indice doit
        être traduit vers les vrais emplacements.
        """
        if move.source != "freecell" and move.dest != "freecell":
            return move
        occupied = [index for index, card in enumerate(state.freecells) if card is not None]
        empty = [index for index, card in enumerate(state.freecells) if card is None]
        source_index = move.source_index
        dest_index = move.dest_index
        if move.source == "freecell" and 0 <= move.source_index < len(occupied):
            source_index = occupied[move.source_index]
        if move.dest == "freecell" and empty:
            # Les cellules vides sont interchangeables : on vise la première,
            # exactement comme la liste de coups proposée à l'interface.
            dest_index = empty[0]
        return Move(move.source, source_index, move.dest, dest_index, move.count)

    @staticmethod
    def _visible_legal_moves(state: State) -> list[Move]:
        """Coups proposés à l'interface, avec une seule cellule vide cible.

        Les cellules libres sont interchangeables ; proposer une seule
        destination stabilise les indices et simplifie le glisser-déposer.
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
    # Analyse, indices, solution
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
                raise ApiError("Cette partie est terminée.", 409)
            state = session.state
            key = state.canonical_key()
            cached = session.solution_cache.get(key)
        if level not in ("light", "medium", "full"):
            raise ApiError("Niveau d'indice inconnu.", 422)

        result: SolveResult | None = None
        moves = cached.moves if cached else None
        if moves is None:
            result = solve(state, time_limit=config.HINT_TIME_LIMIT)
            if result.status == "solved":
                moves = result.solution
                with self.lock:
                    if session.state.canonical_key() == key:
                        session.solution_cache[key] = CachedSolution(moves, result.status, result.message)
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
                    "text": result.message or "Aucune solution trouvée dans le délai.",
                    "alert": alert,
                    "verdict": result.verdict,
                    "latency_ms": latency_ms,
                    "cache_hit": False,
                    "check": dict(session.check),
                }
        with self.lock:
            if session.state.canonical_key() != key:
                raise ApiError("La position a changé pendant la recherche d'indice.", 409)
            adapted_moves = [self._adapt_freecell_move(state, moves[0]), *moves[1:]] if moves else []
            hint = build_hint(state, adapted_moves, level)
            session.hints += 1
            if level == "full":
                session.full_hints += 1
            latency_ms = round((time.monotonic() - started) * 1000, 1)
            hint["check"] = dict(session.check)
            hint["hints_used"] = session.hints
            hint["latency_ms"] = latency_ms
            hint["cache_hit"] = cached is not None
            hint["verdict"] = "solvable"
            logger.info(
                "hint game=%s level=%s cache=%s latency=%.1fms",
                session.id,
                level,
                "hit" if cached is not None else "miss",
                latency_ms,
            )
            return hint

    def solution(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            state = session.state
            key = state.canonical_key()
            cached = session.solution_cache.get(key)
        moves = cached.moves if cached else None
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
            moves = result.solution
            source = "solver"
            with self.lock:
                if session.state.canonical_key() == key:
                    session.solution_cache[key] = CachedSolution(moves)
        compacted = state.compact_freecells()
        steps = explain_solution(compacted, moves, include_states=True)
        return {
            "available": True,
            "status": "solved",
            "source": source,
            "count": len(steps),
            "steps": steps,
            "state": compacted.to_dict(),
        }

    def deal_solution(self, deal_id: int) -> dict[str, Any]:
        row = self.db.get_deal(deal_id)
        if row is None:
            raise ApiError("Donne introuvable.", 404)
        state = State.from_text(row["initial_state"])
        moves = self._stored_solution(row)
        if not moves:
            return {"available": False, "text": "Solution absente pour cette donne."}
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
    # Annuler / rétablir / recommencer / dernier coup sûr
    # ------------------------------------------------------------------
    def undo(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("Impossible d'annuler une partie terminée.", 409)
            if not session.history:
                return self._payload(session, message="Aucun coup à annuler.")
            session.future.append(session.snapshot())
            snapshot = session.history.pop()
            session.restore(snapshot)
            session.last_safe = session.safe_snapshots.get(session.state.canonical_key())
            return self._payload(session, message="Coup annulé.", include_plan=True)

    def redo(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("Impossible de rétablir une partie terminée.", 409)
            if not session.future:
                return self._payload(session, message="Aucun coup à rétablir.")
            session.history.append(session.snapshot())
            snapshot = session.future.pop()
            session.restore(snapshot)
            session.last_safe = session.safe_snapshots.get(session.state.canonical_key())
            if not session.no_net:
                self._schedule_check(session)
            return self._payload(session, message="Coup rétabli.", include_plan=True)

    def restart(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("Cette partie est terminée. Lancez une nouvelle donne.", 409)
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
                    session.solution_cache[current.canonical_key()] = CachedSolution(stored)
                elif len(stored) >= len(auto_start) and all(
                    stored[index].source == move.source
                    and stored[index].source_index == move.source_index
                    and stored[index].dest == move.dest
                    and stored[index].dest_index == move.dest_index
                    and stored[index].count == move.count
                    for index, move in enumerate(auto_start)
                ):
                    session.solution_cache[current.canonical_key()] = CachedSolution(
                        stored[len(auto_start) :]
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
                    "message": "Position initiale vérifiée par le solveur.",
                    "solution_length": session.solution_length,
                    "stats": {},
                    "alert": None,
                }
            return self._payload(
                session,
                include_plan=True,
                auto_moves=self._describe_auto_moves(session.initial_state, auto_start),
                message="Donne recommencée.",
            )

    def last_safe(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                raise ApiError("Cette partie est terminée.", 409)
            if session.last_safe is None:
                raise ApiError("Aucun coup sûr enregistré.", 409)
            if session.last_safe.state == session.state:
                return self._payload(session, message="Vous êtes déjà sur le dernier coup sûr.")
            session.future.append(session.snapshot())
            snapshot = session.last_safe
            session.restore(snapshot)
            session.last_safe = session.safe_snapshots.get(session.state.canonical_key())
            session.check = {
                "status": "solved",
                "verdict": "solvable",
                "message": "Dernier coup sûr vérifié.",
                "solution_length": session.solution_length,
                "stats": {},
                "alert": None,
            }
            return self._payload(
                session,
                include_plan=True,
                message="Retour au dernier coup sûr.",
            )

    def abandon(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        with self.lock:
            if session.ended:
                return self._payload(session)
            self._finish(session, "lost" if session.proven_lost else "abandoned")
            return self._payload(session, message="Partie abandonnée.")

    # ------------------------------------------------------------------
    # Vérification de solvabilité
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
        # Si le joueur a déjà joué un autre coup, la vérification est devenue
        # inutile : on l'abandonne avant de lancer un sous-processus.
        with self.lock:
            session = self.sessions.get(session_id)
            if session is None or session.ended or session.state.canonical_key() != key:
                return
        started = time.monotonic()
        try:
            result = solve(state, time_limit=config.CHECK_TIME_LIMIT)
        except Exception as exc:  # pragma: no cover - garde-fou
            logger.exception("Erreur pendant la vérification de solvabilité")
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
                session.solution_cache[key] = CachedSolution(result.solution, "solved", result.message)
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
                    "Vérification de solvabilité non concluante pour %s : %s (%.2fs).",
                    session.id,
                    result.status,
                    result.stats.elapsed,
                )
            if current_key == key:
                session.check = payload
            # Un résultat périmé reste utile pour le cache, mais ne doit pas
            # écraser l'état de vérification de la position courante.

    # ------------------------------------------------------------------
    # Finalisation et charge utile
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
            "Partie %s terminée (%s) en %s coups, %s indices, %s erreurs.",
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
            label = "Position importée (solvabilité incertaine)" if uncertain_import else "Position importée"
            source_label = "Importée"
        elif row.get("source") == "ms":
            label = f"Donne Microsoft n° {row.get('number')}"
            source_label = "Microsoft"
        else:
            label = f"Donne aléatoire (graine {row.get('seed')})"
            source_label = "Aléatoire"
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
