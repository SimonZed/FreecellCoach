"""Flask application for FreeCell Coach.

HTML routes plus a JSON API. The server remains the source of truth: every
move, every hint and every solvability check goes through the engine.

It also serves the game to resume at launch (``/api/game/current``), the player's
preferences (``/api/settings``, with its reset) and the reset of all progress
(``/api/progress/reset``). The saved theme is applied when the page is built.
"""

from __future__ import annotations

import atexit
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

import config
from coach.analyzer import analyze
from coach.lessons import (
    complete_lesson,
    get_lesson,
    grade_lesson,
    lessons_with_progress,
    sync_progress,
)
from coach.narration import is_enabled as narration_enabled
from coach.narration import narrate
from coach.plan import build_plan
from coach.texts import TEXTS
from db.migrator import DatabaseTooNewError
from db.repository import Database
from engine.rules import legal_moves, describe_move
from engine.state import State
from preferences import clean_preferences, default_preferences, load_preferences
from game_service import ApiError, GameService
from solver import fcsolve_available, solve
from workers.deal_pool import DealPool

logger = logging.getLogger("freecell_coach.app")


def create_app(
    *,
    start_pool: bool = True,
    db_path: Path | str | None = None,
    seed_path: Path | str | None = None,
) -> Flask:
    """Application factory (useful for tests with a temporary database)."""
    config.ensure_directories()
    config.configure_logging()
    if db_path is None:
        config.ensure_working_database()

    app = Flask(
        __name__,
        static_folder=str(config.STATIC_DIR),
        template_folder=str(config.TEMPLATES_DIR),
    )
    app.config["SECRET_KEY"] = config.SECRET_KEY
    app.config["JSON_AS_ASCII"] = False

    starter_deals = Path(seed_path) if seed_path is not None else config.SEED_DB_PATH
    database = Database(db_path) if db_path is not None else Database()
    database.init_schema()
    if seed_path is not None:
        inserted = database.merge_seed(seed_path)
        if inserted:
            logger.info("%s deal(s) added from the seed database.", inserted)
    sync_progress(database)
    pool = DealPool(database)
    service = GameService(database, pool)
    if start_pool and config.POOL_ENABLED:
        pool.start()

    app.extensions["freecell_db"] = database
    app.extensions["freecell_pool"] = pool
    app.extensions["freecell_service"] = service

    def shutdown() -> None:
        pool.stop()
        service.shutdown()

    atexit.register(shutdown)

    # ------------------------------------------------------------------
    # Pages
    # ------------------------------------------------------------------
    @app.get("/")
    def index() -> str:
        return render_template(
            "index.html",
            texts=TEXTS,
            lessons=lessons_with_progress(database),
            card_formats=_card_formats(),
            preferences=load_preferences(database),
            config={
                "pool_enabled": config.POOL_ENABLED,
                "auto_play": config.AUTO_PLAY_DEFAULT,
                "no_net": config.NO_NET_DEFAULT,
                "hint_time_limit": config.HINT_TIME_LIMIT,
            },
        )

    @app.get("/api/health")
    def health() -> Any:
        return jsonify(
            {
                "ok": True,
                "version": config.APP_VERSION,
                "solver_c": fcsolve_available(),
                "pool": pool.summary(),
                "db": str(database.path),
            }
        )

    @app.get("/api/texts")
    def texts() -> Any:
        return jsonify(TEXTS)

    # ------------------------------------------------------------------
    # Deals and games
    # ------------------------------------------------------------------
    @app.route("/api/deal/new", methods=["GET", "POST"])
    def new_deal() -> Any:
        data = _request_data()
        level = int(data.get("level", 1))
        source = str(data.get("source", "pool"))
        number = data.get("number")
        seed = data.get("seed")
        no_net = data.get("no_net")
        auto_play = data.get("auto_play")
        cells = data.get("cells", data.get("freecells"))
        no_net_flag = _as_bool(no_net) if no_net is not None else None
        mode = str(data.get("mode", "no_net" if no_net_flag else "normal"))
        if number is not None and source == "pool":
            source = "ms"
        payload = service.new_game(
            level=level,
            source=source,
            number=int(number) if number not in (None, "") else None,
            seed=int(seed) if seed not in (None, "") else None,
            mode=mode,
            no_net=no_net_flag,
            auto_play=_as_bool(auto_play) if auto_play is not None else None,
            cells=int(cells) if cells not in (None, "") else None,
        )
        return jsonify(payload)

    @app.get("/api/deal/ms/<int:number>")
    def deal_ms(number: int) -> Any:
        cells = request.args.get("cells")
        payload = service.new_game(
            level=1,
            source="ms",
            number=number,
            cells=int(cells) if cells not in (None, "") else None,
        )
        return jsonify(payload)

    @app.post("/api/game/import")
    @app.post("/api/deal/import")
    def import_game() -> Any:
        data = _request_data()
        state = _parse_state_payload(data)
        no_net = data.get("no_net")
        auto_play = data.get("auto_play")
        allow_uncertain = data.get("allow_uncertain")
        payload = service.new_game_from_state(
            state,
            mode=str(data.get("mode", "import")),
            no_net=_as_bool(no_net) if no_net is not None else None,
            auto_play=_as_bool(auto_play) if auto_play is not None else None,
            allow_uncertain=_as_bool(allow_uncertain) if allow_uncertain is not None else False,
        )
        return jsonify(payload)

    @app.route("/api/deal/random", methods=["GET", "POST"])
    def deal_random() -> Any:
        data = _request_data()
        seed = data.get("seed")
        cells = data.get("cells", data.get("freecells"))
        payload = service.new_game(
            level=int(data.get("level", 1)),
            source="random",
            seed=int(seed) if seed not in (None, "") else None,
            mode=str(data.get("mode", "normal")),
            no_net=_as_bool(data.get("no_net")) if data.get("no_net") is not None else None,
            auto_play=_as_bool(data.get("auto_play")) if data.get("auto_play") is not None else None,
            cells=int(cells) if cells not in (None, "") else None,
        )
        return jsonify(payload)

    @app.get("/api/game/current")
    def current_game() -> Any:
        """Game in progress, kept between two launches (null if there is none)."""
        return jsonify({"game": service.current_game()})

    @app.get("/api/game/<session_id>")
    def game_state(session_id: str) -> Any:
        include_plan = request.args.get("plan", "1") not in ("0", "false", "False")
        return jsonify(service.state_payload(session_id, include_plan=include_plan))

    @app.post("/api/move")
    def play_move() -> Any:
        data = _request_data()
        session_id = _required(data, "game_id")
        move = data.get("move")
        if not isinstance(move, dict):
            raise ApiError("Move is missing or malformed.", 422)
        return jsonify(service.play_move(session_id, move))

    @app.post("/api/undo")
    def undo() -> Any:
        data = _request_data()
        return jsonify(service.undo(_required(data, "game_id")))

    @app.post("/api/redo")
    def redo() -> Any:
        data = _request_data()
        return jsonify(service.redo(_required(data, "game_id")))

    @app.post("/api/restart")
    def restart() -> Any:
        data = _request_data()
        return jsonify(service.restart(_required(data, "game_id")))

    @app.post("/api/last-safe")
    def last_safe() -> Any:
        data = _request_data()
        return jsonify(service.last_safe(_required(data, "game_id")))

    @app.post("/api/abandon")
    def abandon() -> Any:
        data = _request_data()
        return jsonify(service.abandon(_required(data, "game_id")))

    # ------------------------------------------------------------------
    # Coach
    # ------------------------------------------------------------------
    @app.post("/api/hint")
    def hint() -> Any:
        data = _request_data()
        session_id = _required(data, "game_id")
        level = str(data.get("level", "medium"))
        return jsonify(service.hint(session_id, level))

    @app.post("/api/analyze")
    def analyze_route() -> Any:
        data = _request_data()
        if data.get("game_id"):
            return jsonify(service.analyze_game(str(data["game_id"])))
        state = _parse_state_payload(data)
        plan = build_plan(state)
        report = analyze(state)
        return jsonify(
            {
                "state": state.to_dict(),
                "plan": plan,
                "analysis": report.to_dict(),
                "legal_moves": [describe_move(state, move) for move in legal_moves(state)],
            }
        )

    @app.route("/api/check", methods=["GET", "POST"])
    def check() -> Any:
        data = _request_data()
        session_id = data.get("game_id") or request.args.get("game_id")
        if session_id:
            return jsonify(service.check_status(str(session_id)))
        state = _parse_state_payload(data if data else request.args.to_dict())
        started = time.monotonic()
        result = solve(state, time_limit=config.CHECK_TIME_LIMIT)
        latency_ms = round((time.monotonic() - started) * 1000, 1)
        logger.info(
            "api.check verdict=%s latency=%.1fms expanded=%s",
            result.verdict,
            latency_ms,
            result.stats.expanded,
        )
        return jsonify(
            {
                "status": result.status,
                "verdict": result.verdict,
                "message": result.message,
                "stats": result.stats.to_dict(),
                "solution_length": len(result.solution),
                "solvable": result.verdict == "solvable",
                "certain": result.certain,
                "latency_ms": latency_ms,
                "state_key": state.canonical_hash(),
            }
        )

    @app.post("/api/narration")
    def narration_route() -> Any:
        data = _request_data()
        session_id = data.get("game_id")
        if not session_id:
            raise ApiError("Missing game_id parameter.", 422)
        session = service.get_session(str(session_id))
        plan = build_plan(session.state)
        report = plan["analysis"]
        result = narrate(report, plan, context="current position")
        result["ai_enabled"] = narration_enabled()
        return jsonify(result)

    @app.get("/api/solution/<int:deal_id>")
    def solution_for_deal(deal_id: int) -> Any:
        return jsonify(service.deal_solution(deal_id))

    @app.get("/api/solution")
    def solution_for_game() -> Any:
        session_id = request.args.get("game_id")
        if not session_id:
            raise ApiError("Missing game_id parameter.", 422)
        return jsonify(service.solution(session_id))

    # ------------------------------------------------------------------
    # Positions (import / export)
    # ------------------------------------------------------------------
    @app.post("/api/position/import")
    def import_position() -> Any:
        data = _request_data()
        state = _parse_state_payload(data)
        report = analyze(state)
        plan = build_plan(state, report)
        return jsonify(
            {
                "state": state.to_dict(),
                "state_text": state.to_text(),
                "position_code": state.position_code(),
                "analysis": report.to_dict(),
                "plan": plan,
                "legal_moves": [describe_move(state, move) for move in legal_moves(state)],
            }
        )

    @app.post("/api/position/export")
    def export_position() -> Any:
        data = _request_data()
        session_id = data.get("game_id")
        if session_id:
            session = service.get_session(str(session_id))
            state = session.state
        else:
            state = _parse_state_payload(data)
        return jsonify(
            {
                "state_text": state.to_text(),
                "position_code": state.position_code(),
                "state": state.to_dict(),
            }
        )

    # ------------------------------------------------------------------
    # Lessons, statistics, settings, deal pool
    # ------------------------------------------------------------------
    @app.get("/api/lessons")
    def lessons() -> Any:
        return jsonify({"lessons": lessons_with_progress(database)})

    @app.get("/api/lessons/<lesson_id>")
    def lesson_detail(lesson_id: str) -> Any:
        lesson = get_lesson(lesson_id)
        if lesson is None:
            raise ApiError("Lesson not found.", 404)
        progress = database.get_progress().get(lesson_id, {})
        data = dict(lesson)
        data.pop("_file", None)
        data["status"] = progress.get("status", "locked")
        data["attempts"] = int(progress.get("attempts", 0))
        return jsonify(data)

    @app.post("/api/lessons/<lesson_id>/submit")
    def submit_lesson(lesson_id: str) -> Any:
        progress = database.get_progress().get(lesson_id, {})
        if progress.get("status") == "locked":
            raise ApiError("This lesson is still locked.", 403)
        data = _request_data()
        answers = data.get("answers", [])
        if not isinstance(answers, list):
            raise ApiError("Invalid answers.", 422)
        result = grade_lesson(lesson_id, [int(value) for value in answers])
        if result.get("passed"):
            result.update(complete_lesson(lesson_id, database))
            result["lessons"] = lessons_with_progress(database)
        return jsonify(result)

    @app.post("/api/lessons/<lesson_id>/complete")
    def finish_lesson(lesson_id: str) -> Any:
        progress = database.get_progress().get(lesson_id, {})
        if progress.get("status") == "locked":
            raise ApiError("This lesson is still locked.", 403)
        result = complete_lesson(lesson_id, database)
        result["lessons"] = lessons_with_progress(database)
        return jsonify(result)

    @app.get("/api/stats")
    def stats() -> Any:
        data = database.stats()
        progress = database.get_progress()
        completed = sum(1 for item in progress.values() if item.get("status") == "completed")
        data["lessons_completed"] = completed
        data["lessons_total"] = len(progress)
        return jsonify(data)

    @app.route("/api/settings", methods=["GET", "POST"])
    def settings() -> Any:
        preferences = load_preferences(database)
        if request.method == "GET":
            return jsonify(preferences)
        preferences = clean_preferences({**preferences, **_request_data()})
        database.set_setting("preferences", preferences)
        return jsonify(preferences)

    @app.post("/api/settings/reset")
    def reset_settings() -> Any:
        """Put every preference back to its default; progress is not touched."""
        preferences = default_preferences()
        database.set_setting("preferences", preferences)
        return jsonify(preferences)

    @app.post("/api/progress/reset")
    def reset_progress() -> Any:
        """Erase all progress; preferences are not touched."""
        count = service.reset_progress(starter_deals)
        sync_progress(database)
        return jsonify(
            {"ok": True, "starter_deals": count, "lessons": lessons_with_progress(database)}
        )

    @app.get("/api/pool")
    def pool_status() -> Any:
        return jsonify(pool.summary())

    # ------------------------------------------------------------------
    # Errors
    # ------------------------------------------------------------------
    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError) -> Any:
        return jsonify({"error": error.message, "status": error.status}), error.status

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException) -> Any:
        status = error.code or 500
        if request.path.startswith("/api/"):
            return jsonify({"error": error.description, "status": status}), status
        if status == 404:
            return render_template("404.html"), 404
        return error.description, status

    @app.errorhandler(Exception)
    def unhandled(error: Exception) -> Any:
        logger.exception("Unhandled error: %s", error)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        return "Internal server error.", 500

    return app


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _card_formats() -> dict[str, Any]:
    """Load the SVG/PNG manifest produced by ``tools/import_cards.py``."""
    path = config.STATIC_DIR / "cards" / "formats.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"cards": {}}
    return data if isinstance(data, dict) else {"cards": {}}


def _request_data() -> dict[str, Any]:
    if request.is_json:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}
    return {key: value for key, value in request.values.items()}


def _required(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not value:
        raise ApiError(f"Missing {key} parameter.", 422)
    return str(value)


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _parse_state_payload(data: dict[str, Any]) -> State:
    if "state" in data:
        state_data = data["state"]
        if isinstance(state_data, dict):
            try:
                return State.from_dict(state_data)
            except (KeyError, TypeError, ValueError) as exc:
                raise ApiError(f"Invalid position: {exc}", 422) from exc
        if isinstance(state_data, str):
            try:
                return State.from_text(state_data)
            except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                raise ApiError(f"Invalid position: {exc}", 422) from exc
    if "state_text" in data and isinstance(data["state_text"], str):
        raw = data["state_text"].strip()
        try:
            return State.from_text(raw)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            # The field also accepts a base64/zip position_code produced by
            # /api/position/export.
            try:
                return State.from_position_code(raw)
            except Exception as exc:
                raise ApiError(f"Invalid position: {exc}", 422) from exc
    if "position_code" in data and isinstance(data["position_code"], str):
        try:
            return State.from_position_code(data["position_code"])
        except Exception as exc:
            raise ApiError(f"Invalid position code: {exc}", 422) from exc
    raise ApiError("No position supplied (state, state_text or position_code).", 422)


# The global application is only created outside pytest to avoid starting a
# background worker during unit tests.
_startup_error: Exception | None = None
if "pytest" not in sys.modules and os.environ.get("FREECELL_SKIP_GLOBAL_APP") != "1":
    try:
        app = create_app()
    except DatabaseTooNewError as exc:
        app = None  # type: ignore[assignment]
        _startup_error = exc
else:  # pragma: no cover - tests and benchmark scripts
    app = None  # type: ignore[assignment]


if __name__ == "__main__":
    if _startup_error is not None:
        print(f"Could not start FreeCell Coach: {_startup_error}", file=sys.stderr)
        raise SystemExit(2)
    config.configure_logging()
    application = app or create_app()
    application.run(host=config.HOST, port=config.PORT, debug=config.DEBUG, threaded=True)
