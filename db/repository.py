"""SQLite access: deals, games, moves, progress, settings and saved game.

Each method opens its own short-lived connection: this is simple, safe with
respect to Flask server threads and the background worker, and sufficient for
a single-user local application.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import config
from db.migrator import migrate

logger = logging.getLogger("freecell_coach.db")

_SEED_COLUMNS = (
    "deal_key",
    "source",
    "number",
    "seed",
    "level",
    "difficulty_score",
    "min_freecells",
    "initial_state",
    "solution",
    "solver_stats",
    "solution_length",
    "in_pool",
    "used_count",
    "last_used_at",
    "created_at",
)


def utc_now() -> str:
    """ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """Small SQLite repository without an ORM."""

    def __init__(
        self,
        path: Path | str | None = None,
        *,
        backup_dir: Path | str | None = None,
    ) -> None:
        self.path = Path(path) if path else config.DB_PATH
        self.backup_dir = Path(backup_dir) if backup_dir is not None else None

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(
            self.path,
            timeout=config.SQLITE_TIMEOUT,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
        finally:
            connection.close()

    def init_schema(self) -> None:
        """Apply missing migrations and durable settings.

        The version check and any backup happen before any write. A database
        created by a newer version raises
        :class:`db.migrator.DatabaseTooNewError`.
        """
        migrate(self.path, backup_dir=self.backup_dir)
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                "UPDATE games SET result = 'abandoned', ended_at = ? "
                "WHERE ended_at IS NULL AND result IS NULL "
                # The saved game is still in progress: it is resumed later.
                "AND id NOT IN (SELECT game_id FROM saved_game)",
                (utc_now(),),
            )

    def merge_seed(self, seed_path: Path | str) -> int:
        """Insert deals missing from a seed database without changing anything else.

        The unique key is ``deal_key`` (source plus Microsoft number or seed).
        Existing deals, games, moves, statistics and preferences are never
        modified: a deal won earlier therefore stays out of the pool.
        """
        rows = self._read_seed(seed_path)
        if not rows:
            return 0
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                inserted = self._insert_seed(connection, rows)
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise
        if inserted:
            logger.info("%s seed deal(s) added to the pool.", inserted)
        return inserted

    def _read_seed(self, seed_path: Path | str) -> list[sqlite3.Row]:
        """Deals of the seed database, or an empty list if it is unusable."""
        seed = Path(seed_path)
        if not seed.is_file():
            logger.warning("Seed database missing: %s", seed)
            return []
        if seed.resolve() == self.path.resolve():
            return []
        try:
            source = sqlite3.connect(
                f"{seed.resolve().as_uri()}?mode=ro",
                uri=True,
                timeout=config.SQLITE_TIMEOUT,
            )
            source.row_factory = sqlite3.Row
        except sqlite3.Error as exc:
            logger.warning("Unreadable seed database (%s): %s", seed, exc)
            return []

        try:
            return source.execute(f"SELECT {', '.join(_SEED_COLUMNS)} FROM deals").fetchall()
        except sqlite3.Error as exc:
            logger.warning("deals table missing from seed database %s: %s", seed, exc)
            return []
        finally:
            source.close()

    @staticmethod
    def _insert_seed(connection: sqlite3.Connection, rows: list[sqlite3.Row]) -> int:
        """Insert the missing deals inside the caller's transaction."""
        inserted = 0
        placeholders = ", ".join("?" for _ in _SEED_COLUMNS)
        for row in rows:
            cursor = connection.execute(
                f"INSERT OR IGNORE INTO deals ({', '.join(_SEED_COLUMNS)}) "
                f"VALUES ({placeholders})",
                tuple(row[column] for column in _SEED_COLUMNS),
            )
            inserted += int(cursor.rowcount or 0)
        return inserted

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------
    def reset_progress(self, seed_path: Path | str) -> int:
        """Erase all progress and return to the starter deals.

        Games, moves, statistics, won deals, the saved game and the lessons
        progress are deleted in one transaction. Settings are not touched.
        Nothing is erased if the starter deals cannot be read. Returns the
        number of starter deals.
        """
        rows = self._read_seed(seed_path)
        if not rows:
            raise RuntimeError("The starter deals could not be read; nothing was erased.")
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                for table in ("saved_game", "moves", "games", "progress", "deals"):
                    connection.execute(f"DELETE FROM {table}")
                inserted = self._insert_seed(connection, rows)
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise
        logger.info("Progress erased; the pool is back to %s starter deals.", inserted)
        return inserted

    # ------------------------------------------------------------------
    # Game in progress
    # ------------------------------------------------------------------
    def save_game(self, game_id: int, data: str) -> None:
        """Keep the game in progress (a single one at a time)."""
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO saved_game (id, game_id, data, saved_at) VALUES (1, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET game_id = excluded.game_id, "
                "data = excluded.data, saved_at = excluded.saved_at",
                (game_id, data, utc_now()),
            )

    def load_saved_game(self) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT game_id, data FROM saved_game").fetchone()
            return dict(row) if row else None

    def discard_saved_game(self) -> None:
        """Set aside an unusable saved game and close it as abandoned."""
        saved = self.load_saved_game()
        if saved is None:
            return
        copy = self.path.with_name("saved_game.bak.json")
        try:
            copy.write_text(str(saved["data"]), encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not keep a copy of the saved game: %s", exc)
        with self.connect() as connection:
            connection.execute("DELETE FROM saved_game")
            connection.execute(
                "UPDATE games SET result = 'abandoned', ended_at = ? "
                "WHERE id = ? AND result IS NULL",
                (utc_now(), saved["game_id"]),
            )

    # ------------------------------------------------------------------
    # Deals
    # ------------------------------------------------------------------
    @staticmethod
    def deal_key(source: str, number: int | None, seed: str | None) -> str:
        if source == "ms" and number is not None:
            return f"ms:{number}"
        return f"random:{seed or 'unknown'}"

    def save_deal(
        self,
        *,
        source: str,
        number: int | None,
        seed: str | None,
        level: int,
        difficulty_score: float,
        min_freecells: int,
        initial_state: str,
        solution: str,
        solver_stats: str,
        solution_length: int,
        in_pool: bool = True,
    ) -> int:
        """Insert a verified deal and return its identifier."""
        key = self.deal_key(source, number, seed)
        now = utc_now()
        with self.connect() as connection:
            existing = connection.execute(
                "SELECT id FROM deals WHERE deal_key = ?", (key,)
            ).fetchone()
            if existing:
                connection.execute(
                    "UPDATE deals SET level = ?, difficulty_score = ?, min_freecells = ?, "
                    "initial_state = ?, solution = ?, solver_stats = ?, solution_length = ?, "
                    # A won deal never comes back to the pool.
                    "in_pool = CASE WHEN won_at IS NULL THEN ? ELSE 0 END WHERE id = ?",
                    (
                        level,
                        difficulty_score,
                        min_freecells,
                        initial_state,
                        solution,
                        solver_stats,
                        solution_length,
                        1 if in_pool else 0,
                        existing["id"],
                    ),
                )
                return int(existing["id"])
            cursor = connection.execute(
                "INSERT INTO deals (deal_key, source, number, seed, level, difficulty_score, "
                "min_freecells, initial_state, solution, solver_stats, solution_length, in_pool, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    key,
                    source,
                    number,
                    seed,
                    level,
                    difficulty_score,
                    min_freecells,
                    initial_state,
                    solution,
                    solver_stats,
                    solution_length,
                    1 if in_pool else 0,
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def get_deal(self, deal_id: int) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
            return dict(row) if row else None

    def find_deal(self, source: str, number: int | None = None, seed: str | None = None) -> dict[str, Any] | None:
        key = self.deal_key(source, number, seed)
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM deals WHERE deal_key = ?", (key,)).fetchone()
            return dict(row) if row else None

    def pick_pool_deal(self, level: int, max_freecells: int | None = None) -> dict[str, Any] | None:
        """Verified deal of the requested level, least recently used.

        ``max_freecells`` filters deals solvable with the requested variant
        (the deal's minimum cell count must be less than or equal to it).
        """
        cell_clause = ""
        cell_params: tuple[int, ...] = ()
        if max_freecells is not None:
            cell_clause = " AND COALESCE(min_freecells, 4) <= ?"
            cell_params = (int(max_freecells),)
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM deals WHERE in_pool = 1 AND level = ?" + cell_clause +
                " ORDER BY used_count ASC, COALESCE(last_used_at, '') ASC, id ASC LIMIT 1",
                (level, *cell_params),
            ).fetchone()
            if row:
                return dict(row)
            # Fallback: nearest level, never block the player.
            row = connection.execute(
                "SELECT * FROM deals WHERE in_pool = 1" + cell_clause +
                " ORDER BY ABS(level - ?) ASC, used_count ASC, id ASC LIMIT 1",
                (*cell_params, level),
            ).fetchone()
            return dict(row) if row else None

    def count_pool(self, level: int | None = None) -> int:
        with self.connect() as connection:
            if level is None:
                row = connection.execute("SELECT COUNT(*) AS n FROM deals WHERE in_pool = 1").fetchone()
            else:
                row = connection.execute(
                    "SELECT COUNT(*) AS n FROM deals WHERE in_pool = 1 AND level = ?", (level,)
                ).fetchone()
            return int(row["n"]) if row else 0

    def pool_summary(self) -> dict[str, int]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT level, COUNT(*) AS n FROM deals WHERE in_pool = 1 GROUP BY level"
            ).fetchall()
            return {str(level): int(n) for level, n in ((row["level"], row["n"]) for row in rows)}

    def mark_deal_used(self, deal_id: int) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE deals SET used_count = used_count + 1, last_used_at = ? WHERE id = ?",
                (utc_now(), deal_id),
            )

    def random_pool_deal(self, exclude_ids: list[int] | None = None) -> dict[str, Any] | None:
        """A random deal from the pool (for discovery mode)."""
        with self.connect() as connection:
            if exclude_ids:
                placeholders = ",".join("?" for _ in exclude_ids)
                row = connection.execute(
                    f"SELECT * FROM deals WHERE in_pool = 1 AND id NOT IN ({placeholders}) "
                    "ORDER BY RANDOM() LIMIT 1",
                    exclude_ids,
                ).fetchone()
            else:
                row = connection.execute(
                    "SELECT * FROM deals WHERE in_pool = 1 ORDER BY RANDOM() LIMIT 1"
                ).fetchone()
            return dict(row) if row else None

    # ------------------------------------------------------------------
    # Games and moves
    # ------------------------------------------------------------------
    def start_game(self, deal_id: int, *, level: int, mode: str = "normal") -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO games (deal_id, started_at, mode, level) VALUES (?, ?, ?, ?)",
                (deal_id, utc_now(), mode, level),
            )
            return int(cursor.lastrowid)

    def finish_game(
        self,
        game_id: int,
        *,
        result: str,
        moves_count: int,
        time_seconds: float,
        hints: int,
        full_hints: int,
        errors: int,
        suggested_level: int | None = None,
        summary: dict[str, Any] | None = None,
    ) -> None:
        """Close a game. Its save disappears, and a won deal leaves the pool."""
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "UPDATE games SET ended_at = ?, result = ?, moves_count = ?, time_seconds = ?, "
                "hints = ?, full_hints = ?, errors = ?, suggested_level = ?, summary = ? WHERE id = ?",
                (
                    utc_now(),
                    result,
                    moves_count,
                    round(time_seconds, 2),
                    hints,
                    full_hints,
                    errors,
                    suggested_level,
                    json.dumps(summary, ensure_ascii=False) if summary else None,
                    game_id,
                ),
            )
            connection.execute("DELETE FROM saved_game WHERE game_id = ?", (game_id,))
            if result == "won":
                connection.execute(
                    "UPDATE deals SET in_pool = 0, won_at = COALESCE(won_at, ?) "
                    "WHERE id = (SELECT deal_id FROM games WHERE id = ?)",
                    (utc_now(), game_id),
                )
            connection.execute("COMMIT")

    def record_move(
        self,
        game_id: int,
        number: int,
        move: dict[str, Any],
        labels: list[str] | None = None,
        is_error: bool = False,
        error_type: str | None = None,
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO moves (game_id, n, move_json, labels, is_error, error_type, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    game_id,
                    number,
                    json.dumps(move, ensure_ascii=False),
                    json.dumps(labels or [], ensure_ascii=False),
                    1 if is_error else 0,
                    error_type,
                    utc_now(),
                ),
            )

    def replace_moves(self, game_id: int, entries: list[dict[str, Any]]) -> None:
        """Rewrite a game's persistent history (after undo/redo)."""
        with self.connect() as connection:
            connection.execute("DELETE FROM moves WHERE game_id = ?", (game_id,))
            now = utc_now()
            for entry in entries:
                connection.execute(
                    "INSERT INTO moves (game_id, n, move_json, labels, is_error, error_type, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        game_id,
                        int(entry.get("n", 0)),
                        json.dumps(entry.get("move") or entry, ensure_ascii=False),
                        json.dumps(entry.get("labels") or [], ensure_ascii=False),
                        1 if entry.get("is_error") else 0,
                        entry.get("error_type"),
                        now,
                    ),
                )

    def set_game_suggestion(self, game_id: int, level: int) -> None:
        with self.connect() as connection:
            connection.execute("UPDATE games SET suggested_level = ? WHERE id = ?", (level, game_id))

    def recent_games(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT g.*, d.source, d.number, d.seed, d.level AS deal_level "
                "FROM games g JOIN deals d ON d.id = g.deal_id "
                "ORDER BY g.started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def game_moves(self, game_id: int) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM moves WHERE game_id = ? ORDER BY n", (game_id,)
            ).fetchall()
            return [dict(row) for row in rows]

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------
    def stats(self) -> dict[str, Any]:
        with self.connect() as connection:
            totals = connection.execute(
                "SELECT COUNT(*) AS games, "
                "SUM(CASE WHEN result = 'won' THEN 1 ELSE 0 END) AS wins, "
                "SUM(CASE WHEN result = 'lost' THEN 1 ELSE 0 END) AS losses, "
                "SUM(CASE WHEN result = 'abandoned' THEN 1 ELSE 0 END) AS abandoned, "
                "AVG(CASE WHEN result = 'won' THEN time_seconds END) AS avg_time, "
                "AVG(hints) AS avg_hints, "
                "AVG(errors) AS avg_errors "
                "FROM games WHERE result IS NOT NULL"
            ).fetchone()
            by_level = connection.execute(
                "SELECT level, COUNT(*) AS games, "
                "SUM(CASE WHEN result = 'won' THEN 1 ELSE 0 END) AS wins, "
                "AVG(CASE WHEN result = 'won' THEN time_seconds END) AS avg_time, "
                "AVG(hints) AS avg_hints, AVG(errors) AS avg_errors "
                "FROM games WHERE result IS NOT NULL AND level IS NOT NULL GROUP BY level ORDER BY level"
            ).fetchall()
            errors = connection.execute(
                "SELECT error_type, COUNT(*) AS n FROM moves WHERE is_error = 1 AND error_type IS NOT NULL "
                "GROUP BY error_type ORDER BY n DESC LIMIT 8"
            ).fetchall()
            recent = connection.execute(
                "SELECT result, level, hints, full_hints, errors, time_seconds, mode, started_at "
                "FROM games WHERE result IS NOT NULL ORDER BY started_at DESC LIMIT 12"
            ).fetchall()
        recent_games = [dict(row) for row in recent]
        games = int(totals["games"] or 0) if totals else 0
        wins = int(totals["wins"] or 0) if totals else 0
        return {
            "games": games,
            "wins": wins,
            "losses": int(totals["losses"] or 0) if totals else 0,
            "abandoned": int(totals["abandoned"] or 0) if totals else 0,
            "win_rate": round(wins / games, 3) if games else 0.0,
            "avg_time": round(float(totals["avg_time"] or 0), 1) if totals else 0.0,
            "avg_hints": round(float(totals["avg_hints"] or 0), 2) if totals else 0.0,
            "avg_errors": round(float(totals["avg_errors"] or 0), 2) if totals else 0.0,
            "by_level": [
                {
                    "level": int(row["level"]),
                    "games": int(row["games"]),
                    "wins": int(row["wins"] or 0),
                    "win_rate": round((row["wins"] or 0) / row["games"], 3),
                    "avg_time": round(float(row["avg_time"] or 0), 1),
                    "avg_hints": round(float(row["avg_hints"] or 0), 2),
                    "avg_errors": round(float(row["avg_errors"] or 0), 2),
                }
                for row in by_level
            ],
            "common_errors": [
                {"type": row["error_type"], "count": int(row["n"])} for row in errors
            ],
            "recent": recent_games,
            "pool": self.pool_summary(),
            "suggested_level": self.suggested_level(recent_games),
        }

    def suggested_level(self, recent: list[dict[str, Any]] | None = None) -> int:
        """Suggested level using the 5 wins / 3 abandonments rule."""
        if recent is None:
            with self.connect() as connection:
                rows = connection.execute(
                    "SELECT result, level, hints, full_hints, errors, time_seconds, mode, started_at "
                    "FROM games WHERE result IS NOT NULL ORDER BY started_at DESC LIMIT 12"
                ).fetchall()
                recent = [dict(row) for row in rows]
        else:
            recent = [dict(row) if not isinstance(row, dict) else row for row in recent]
        if not recent:
            return 1
        current = int(recent[0].get("level") or 1)
        last_six = recent[:6]
        if len(last_six) >= 6:
            wins = sum(1 for game in last_six if game.get("result") == "won")
            full_hints = sum(int(game.get("full_hints") or 0) for game in last_six)
            if wins >= 5 and full_hints == 0:
                return min(5, current + 1)
        last_three = recent[:3]
        if len(last_three) >= 3 and all(game.get("result") == "abandoned" for game in last_three):
            return max(1, current - 1)
        return current

    # ------------------------------------------------------------------
    # Progress and settings
    # ------------------------------------------------------------------
    def get_progress(self) -> dict[str, dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM progress").fetchall()
            return {row["lesson_id"]: dict(row) for row in rows}

    def set_progress(self, lesson_id: str, status: str, *, increment_attempts: bool = False) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO progress (lesson_id, status, attempts, updated_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(lesson_id) DO UPDATE SET status = excluded.status, "
                "attempts = progress.attempts + ?, updated_at = excluded.updated_at",
                (
                    lesson_id,
                    status,
                    1 if increment_attempts else 0,
                    utc_now(),
                    1 if increment_attempts else 0,
                ),
            )

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.connect() as connection:
            row = connection.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            if not row:
                return default
            try:
                return json.loads(row["value"])
            except (TypeError, json.JSONDecodeError):
                return row["value"]

    def set_setting(self, key: str, value: Any) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (key, json.dumps(value, ensure_ascii=False), utc_now()),
            )


__all__ = ["Database", "utc_now"]
