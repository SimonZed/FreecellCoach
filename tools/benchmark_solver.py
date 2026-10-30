"""Banc d'essai rapide du solveur sur une plage de donnes.

Rôle
----
Résoudre une plage de donnes Microsoft, compter les statuts et afficher les
plus lentes.

Entrées
-------
Aucune base : les donnes sont générées par ``Deal.from_ms``.

Sortie
------
Rapport console uniquement (statuts, durée, donnes les plus lentes).

Usage
-----
    python tools/benchmark_solver.py --start 1 --count 100
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.deals import Deal
from engine.rules import apply_move
from solver import solve


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--time-limit", type=float, default=10.0)
    args = parser.parse_args()

    statuses: Counter[str] = Counter()
    started = time.monotonic()
    slowest: list[tuple[int, float, str]] = []
    for number in range(args.start, args.start + args.count):
        deal = Deal.from_ms(number)
        state = deal.initial_state()
        result = solve(state, time_limit=args.time_limit)
        statuses[result.status] += 1
        if result.solved:
            current = state
            for move in result.solution:
                current = apply_move(current, move)
            assert current.is_won
        slowest.append((number, result.stats.elapsed, result.status))
        print(number, result.status, len(result.solution), f"{result.stats.elapsed:.2f}s", flush=True)
    slowest.sort(key=lambda item: item[1], reverse=True)
    print()
    print("Statuts :", dict(statuses))
    print("Durée totale :", round(time.monotonic() - started, 1), "s")
    print("Plus lentes :", slowest[:5])


if __name__ == "__main__":
    main()
