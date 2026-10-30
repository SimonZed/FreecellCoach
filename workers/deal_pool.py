"""Pré-génération en arrière-plan de donnes vérifiées.

Le travailleur remplit progressivement un réservoir SQLite de donnes
solubles, classées par difficulté. L'utilisateur ne doit jamais attendre le
solveur : au démarrage, les donnes déjà présentes sont servies immédiatement.
"""

from __future__ import annotations

import json
import logging
import random
import secrets
import threading
import time
from typing import Any

import config
from coach.analyzer import analyze
from db.repository import Database
from engine.deals import Deal, KNOWN_UNSOLVABLE_MS
from solver import solve
from solver.difficulty import DifficultyReport, assess_deal

logger = logging.getLogger("freecell_coach.pool")


class DealPool:
    """Gestionnaire du réservoir de donnes et de son travailleur de fond."""

    def __init__(self, database: Database, *, target: int | None = None) -> None:
        self.db = database
        self.target = config.POOL_TARGET_PER_LEVEL if target is None else target
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._rejected = 0
        self._generated = 0
        self._last_error: str | None = None
        self._attempts_by_level: dict[int, int] = {level: 0 for level in range(1, 6)}

    # ------------------------------------------------------------------
    # Cycle de vie
    # ------------------------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._worker, name="freecell-pool", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def summary(self) -> dict[str, Any]:
        counts = self.db.pool_summary()
        return {
            "target": self.target,
            "counts": counts,
            "generated": self._generated,
            "rejected": self._rejected,
            "running": self.running,
            "last_error": self._last_error,
        }

    # ------------------------------------------------------------------
    # API synchrone
    # ------------------------------------------------------------------
    def get_deal(self, level: int, *, max_freecells: int | None = None) -> dict[str, Any] | None:
        """Sert une donne du niveau demandé, en générant une si nécessaire.

        Avec ``max_freecells``, on ne sert que des donnes dont le minimum de
        cellules est compatible avec la variante (0 à 4).
        """
        level = max(1, min(5, level))
        row = self.db.pick_pool_deal(level, max_freecells=max_freecells)
        if row is not None:
            return row
        # Réservoir vide ou niveau absent : on génère au moins une donne.
        # Pour une variante rare (0 ou 1 cellule), on évite de bloquer la
        # requête en essayant des dizaines de donnes.
        attempts = 0 if max_freecells == 0 else (2 if max_freecells is not None else 5)
        for _ in range(attempts):
            generated = self.generate_one(target_level=level, time_limit=config.SOLVER_TIME_LIMIT)
            if generated:
                row = self.db.pick_pool_deal(level, max_freecells=max_freecells)
                if row:
                    return row
        return self.db.pick_pool_deal(level, max_freecells=max_freecells)

    def get_ms_deal(self, number: int) -> tuple[dict[str, Any] | None, str | None]:
        """Construit (ou récupère) une donne Microsoft précise."""
        if number in KNOWN_UNSOLVABLE_MS:
            return None, "Cette donne Microsoft est connue comme insoluble (#11982)."
        existing = self.db.find_deal("ms", number=number)
        if existing:
            return existing, None
        deal = Deal.from_ms(number)
        row, reason = self._build_and_save(deal, target_level=None)
        return row, reason

    def get_random_deal(self, seed: int | None = None) -> tuple[dict[str, Any] | None, str | None]:
        """Construit une donne aléatoire reproductible."""
        deal = Deal.from_random(seed)
        row, reason = self._build_and_save(deal, target_level=None)
        return row, reason

    def generate_one(self, *, target_level: int | None = None, time_limit: float | None = None) -> dict[str, Any] | None:
        """Génère une donne, la vérifie et l'enregistre si elle est soluble."""
        source = "ms" if random.random() >= config.POOL_RANDOM_RATIO else "random"
        if source == "ms":
            for _ in range(20):
                number = random.randint(1, 1_000_000)
                if number not in KNOWN_UNSOLVABLE_MS:
                    break
            else:
                return None
            deal = Deal.from_ms(number)
        else:
            deal = Deal.from_random(secrets.randbits(64))
        row, _reason = self._build_and_save(deal, target_level=target_level, time_limit=time_limit)
        return row

    # ------------------------------------------------------------------
    # Construction et vérification
    # ------------------------------------------------------------------
    def _build_and_save(
        self,
        deal: Deal,
        *,
        target_level: int | None,
        time_limit: float | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        key_exists = self.db.find_deal(deal.source, number=deal.number, seed=deal.seed)
        if key_exists:
            return key_exists, None
        with self._lock:
            # Re-vérification sous verrou (deux threads peuvent avoir attendu).
            key_exists = self.db.find_deal(deal.source, number=deal.number, seed=deal.seed)
            if key_exists:
                return key_exists, None
            state = deal.initial_state(freecells_count=4)
            started = time.monotonic()
            result = solve(state, time_limit=time_limit or config.SOLVER_TIME_LIMIT)
            if result.status != "solved":
                self._rejected += 1
                reason = f"{deal.identifier} rejetée ({result.status}) : {result.message}"
                logger.warning(reason)
                self._last_error = reason
                return None, reason
            difficulty = assess_deal(
                deal,
                time_limit=time_limit or config.SOLVER_TIME_LIMIT,
                variant_time_limit=config.POOL_VARIANT_TIME_LIMIT,
                main_result=result,
            )
            if not difficulty.solvable:
                self._rejected += 1
                reason = f"{deal.identifier} : difficulté indéterminée."
                logger.warning(reason)
                self._last_error = reason
                return None, reason
            solution_json = json.dumps(
                [move.to_dict() for move in difficulty.solution], ensure_ascii=False
            )
            stats = {
                "solve": result.stats.to_dict(),
                "difficulty": difficulty.to_dict(),
                "generation_seconds": round(time.monotonic() - started, 3),
            }
            deal_id = self.db.save_deal(
                source=deal.source,
                number=deal.number,
                seed=deal.seed,
                level=difficulty.level,
                difficulty_score=difficulty.score,
                min_freecells=difficulty.min_freecells,
                initial_state=state.to_text(),
                solution=solution_json,
                solver_stats=json.dumps(stats, ensure_ascii=False),
                solution_length=difficulty.solution_length,
                in_pool=True,
            )
            self._generated += 1
            self._attempts_by_level[difficulty.level] = self._attempts_by_level.get(difficulty.level, 0) + 1
            logger.info(
                "Donne %s ajoutée : niveau %s, %s états, %s coups.",
                deal.identifier,
                difficulty.level,
                result.stats.expanded,
                difficulty.solution_length,
            )
            row = self.db.get_deal(deal_id)
            if row is None:
                return None, "Enregistrement impossible."
            return row, None

    # ------------------------------------------------------------------
    # Travailleur
    # ------------------------------------------------------------------
    def _worker(self) -> None:
        logger.info("Travailleur de donnes démarré (objectif %s par niveau).", self.target)
        while not self._stop.is_set():
            level = self._next_target_level()
            if level is None:
                self._stop.wait(config.POOL_WORKER_INTERVAL)
                continue
            try:
                self.generate_one(target_level=level)
            except Exception as exc:  # pragma: no cover - garde-fou du thread
                self._last_error = f"{type(exc).__name__}: {exc}"
                logger.exception("Erreur du travailleur de donnes")
                self._stop.wait(config.POOL_WORKER_INTERVAL)
            # Petit throttle : le réservoir se remplit en fond sans monopoliser
            # le processeur ni enchaîner les sous-processus fc-solve.
            self._stop.wait(1.0)
        logger.info("Travailleur de donnes arrêté.")

    def _next_target_level(self) -> int | None:
        counts = {int(level): int(n) for level, n in self.db.pool_summary().items()}
        deficits: list[tuple[int, int, int]] = []
        for level in range(1, 6):
            count = counts.get(level, 0)
            if count < self.target:
                # Favorise les niveaux les plus en retard, mais tourne pour
                # éviter qu'un niveau rare (5) affame les autres.
                deficits.append((level, self.target - count, self._attempts_by_level.get(level, 0)))
        if not deficits:
            return None
        deficits.sort(key=lambda item: (-item[1], item[2], item[0]))
        return deficits[0][0]


def inspect_pool(database: Database) -> dict[str, Any]:
    """Diagnostic lisible du réservoir (tests et CLI)."""
    stats = database.stats()
    return {
        "pool": stats["pool"],
        "suggested_level": stats["suggested_level"],
        "recent": stats["recent"][:3],
    }


def fill_pool(
    database: Database,
    *,
    target: int = 5,
    levels: tuple[int, ...] = (1, 2, 3, 4, 5),
    max_seconds: float = 1800,
) -> dict[str, Any]:
    """Remplit le réservoir jusqu'à ``target`` donnes par niveau.

    Utilisé par la commande de pré-remplissage ; le travailleur de fond fait
    la même chose en continu, sans bloquer le serveur.
    """
    pool = DealPool(database, target=target)
    started = time.monotonic()
    attempts = 0
    while time.monotonic() - started < max_seconds:
        counts = {int(level): int(n) for level, n in database.pool_summary().items()}
        missing = [level for level in levels if counts.get(level, 0) < target]
        if not missing:
            break
        # Priorité au niveau le plus rare, puis aux autres.
        level = min(missing, key=lambda item: (counts.get(item, 0), item))
        row = pool.generate_one(target_level=level)
        attempts += 1
        if row is None:
            continue
        print(
            f"[{attempts}] {row['source']} {row['number'] or row['seed']} -> "
            f"niveau {row['level']} ({row['solution_length']} coups), "
            f"pool {database.pool_summary()}",
            flush=True,
        )
    return {
        "pool": database.pool_summary(),
        "attempts": attempts,
        "elapsed": round(time.monotonic() - started, 1),
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Pré-remplit le réservoir de donnes vérifiées.")
    parser.add_argument("--target", type=int, default=5, help="Donnes cibles par niveau.")
    parser.add_argument("--levels", default="1,2,3,4,5", help="Niveaux à remplir (ex. 1,2,3).")
    parser.add_argument("--max-seconds", type=float, default=1800, help="Durée maximale.")
    parser.add_argument("--db", default=None, help="Chemin SQLite (défaut : data/freecell.db).")
    args = parser.parse_args()
    config.ensure_directories()
    if args.db is None:
        config.ensure_working_database()
    database = Database(args.db)
    database.init_schema()
    levels = tuple(int(part) for part in args.levels.split(",") if part.strip())
    summary = fill_pool(
        database,
        target=args.target,
        levels=levels,
        max_seconds=args.max_seconds,
    )
    print("Réservoir :", summary)


__all__ = ["DealPool", "fill_pool", "inspect_pool", "main"]


if __name__ == "__main__":
    main()
