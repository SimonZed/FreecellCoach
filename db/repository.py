"""Accès SQLite : donnes, parties, coups, progression et réglages.

Chaque méthode ouvre sa propre connexion (courte durée) : c'est simple,
sûr vis-à-vis des threads du serveur Flask et du travailleur de fond, et
suffisant pour une application locale mono-utilisateur.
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


def utc_now() -> str:
    """Horodatage ISO-8601 UTC."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """Petit dépôt SQLite sans ORM."""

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
        """Applique les migrations manquantes et les réglages durables.

        La vérification de version et la sauvegarde éventuelle sont faites
        avant toute écriture. Une base créée par une version plus récente
        lève :class:`db.migrator.DatabaseTooNewError`.
        """
        migrate(self.path, backup_dir=self.backup_dir)
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                "UPDATE games SET result = 'abandoned', ended_at = ? "
                "WHERE ended_at IS NULL AND result IS NULL",
                (utc_now(),),
            )

    def merge_seed(self, seed_path: Path | str) -> int:
        """Insère les donnes absentes d'une base seed, sans rien modifier d'autre.

        La clé d'unicité est ``deal_key`` (source + numéro Microsoft ou
        graine). Les donnes déjà présentes, les parties, les coups, les
        statistiques et les préférences ne sont jamais modifiés.
        """
        seed = Path(seed_path)
        if not seed.is_file():
            logger.warning("Base seed absente : %s", seed)
            return 0
        if seed.resolve() == self.path.resolve():
            return 0

        columns = (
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
        try:
            source = sqlite3.connect(
                f"{seed.resolve().as_uri()}?mode=ro",
                uri=True,
                timeout=config.SQLITE_TIMEOUT,
            )
            source.row_factory = sqlite3.Row
        except sqlite3.Error as exc:
            logger.warning("Base seed illisible (%s) : %s", seed, exc)
            return 0

        try:
            try:
                rows = source.execute(
                    f"SELECT {', '.join(columns)} FROM deals"
                ).fetchall()
            except sqlite3.Error as exc:
                logger.warning("Table deals absente de la base seed %s : %s", seed, exc)
                return 0
        finally:
            source.close()

        inserted = 0
        placeholders = ", ".join("?" for _ in columns)
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                for row in rows:
                    cursor = connection.execute(
                        f"INSERT OR IGNORE INTO deals ({', '.join(columns)}) "
                        f"VALUES ({placeholders})",
                        tuple(row[column] for column in columns),
                    )
                    inserted += int(cursor.rowcount or 0)
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise
        if inserted:
            logger.info("%s donne(s) seed ajoutée(s) au réservoir.", inserted)
        return inserted

    # ------------------------------------------------------------------
    # Donnes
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
        """Insère une donne vérifiée et renvoie son identifiant."""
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
                    "in_pool = ? WHERE id = ?",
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
        """Donne vérifiée du niveau demandé, la moins récemment utilisée.

        ``max_freecells`` filtre les donnes solubles avec la variante demandée
        (le minimum de cellules de la donne doit être inférieur ou égal).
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
            # Repli : niveau le plus proche, pour ne jamais bloquer le joueur.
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
        """Une donne du réservoir au hasard (pour le mode découverte)."""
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
    # Parties et coups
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
        with self.connect() as connection:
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
        """Réécrit l'historique persistant d'une partie (après undo/redo)."""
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
    # Statistiques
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
        """Niveau conseillé selon la règle des 5 victoires / 3 abandons."""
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
    # Progression et réglages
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
