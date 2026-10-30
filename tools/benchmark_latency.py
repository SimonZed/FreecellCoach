"""Benchmark de latence des indices et vérifications sur positions déviées.

Rôle
----
Jouer des positions différentes (marches aléatoires depuis des donnes du
réservoir), puis mesurer :

- ``POST /api/hint`` (solution non cachée) ;
- ``POST /api/check`` sur la même position (vérification synchrone).

Entrées
-------
``data/seed/freecell_seed.db``, copiée dans une base temporaire. Aucune base
de travail n'est modifiée.

Sortie
------
``docs/benchmarks/latency_benchmark.json`` (ou ``--output``).

Usage
-----
    python tools/benchmark_latency.py --positions 50
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_TMP = Path(tempfile.mkdtemp(prefix="fc-latency-")) / "latency.db"

os.environ.setdefault("FREECELL_DATA_DIR", str(_TMP.parent))
os.environ["FREECELL_SKIP_GLOBAL_APP"] = "1"
os.environ["FREECELL_POOL_ENABLED"] = "0"

from app import create_app  # noqa: E402


def percentile(values: list[float], ratio: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, math.ceil(ratio * len(ordered)) - 1))
    return ordered[index]


def start_deviated_position(client, index: int):
    """Crée une donne, la dévie de quelques coups et renvoie le payload."""
    response = client.get("/api/deal/new?level=1&source=pool&auto_play=0&no_net=1&cells=4")
    if response.status_code != 200:
        return None
    data = response.get_json()
    game_id = data["game_id"]
    rng = random.Random(10_000 + index)
    walk = 3 + (index % 11)
    played = 0
    for _ in range(walk):
        moves = data.get("legal_moves") or []
        if not moves:
            break
        move = rng.choice(moves)
        result = client.post(
            "/api/move",
            json={
                "game_id": game_id,
                "move": {
                    key: move[key]
                    for key in ("source", "source_index", "dest", "dest_index", "count")
                },
            },
        )
        if result.status_code != 200:
            break
        data = result.get_json()
        played += 1
        if data.get("finished"):
            return None
    if played < 2:
        return None
    return data


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Benchmark de latence coach.")
    parser.add_argument("--positions", type=int, default=50)
    parser.add_argument(
        "--output",
        default=str(ROOT / "docs" / "benchmarks" / "latency_benchmark.json"),
    )
    args = parser.parse_args()

    seed = ROOT / "data" / "seed" / "freecell_seed.db"
    if not seed.is_file():
        raise SystemExit(
            "data/seed/freecell_seed.db introuvable ; vérifiez la base de départ."
        )
    _TMP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(seed, _TMP)
    application = create_app(start_pool=False, db_path=_TMP)
    application.testing = True
    client = application.test_client()

    rows: list[dict] = []
    attempts = 0
    while len(rows) < args.positions and attempts < args.positions * 4:
        attempts += 1
        data = start_deviated_position(client, attempts)
        if data is None:
            continue
        game_id = data["game_id"]
        state = data["state"]

        started = time.perf_counter()
        hint_response = client.post("/api/hint", json={"game_id": game_id, "level": "full"})
        hint_ms = (time.perf_counter() - started) * 1000
        hint = hint_response.get_json() if hint_response.status_code == 200 else {}

        started = time.perf_counter()
        check_response = client.post("/api/check", json={"state": state})
        check_ms = (time.perf_counter() - started) * 1000
        check = check_response.get_json() if check_response.status_code == 200 else {}

        row = {
            "position": len(rows) + 1,
            "game_id": game_id,
            "deal": data.get("deal", {}).get("label"),
            "hint_ms": round(hint_ms, 1),
            "hint_status": "available" if hint.get("available") else "unavailable",
            "hint_verdict": hint.get("verdict"),
            "hint_cache_hit": hint.get("cache_hit"),
            "check_ms": round(check_ms, 1),
            "check_status": check.get("status"),
            "check_verdict": check.get("verdict"),
        }
        rows.append(row)
        print(
            f"[{len(rows):02d}/{args.positions}] hint {hint_ms:6.0f} ms "
            f"({row['hint_status']}, cache={row['hint_cache_hit']}) · "
            f"check {check_ms:6.0f} ms ({row['check_verdict']})",
            flush=True,
        )

    application.extensions["freecell_service"].shutdown()

    hint_values = [row["hint_ms"] for row in rows]
    check_values = [row["check_ms"] for row in rows]
    summary = {
        "positions": len(rows),
        "target_ms": 2000,
        "hint": {
            "p50_ms": round(percentile(hint_values, 0.50), 1),
            "p95_ms": round(percentile(hint_values, 0.95), 1),
            "max_ms": round(max(hint_values, default=0), 1),
            "under_2s_pct": round(
                100 * sum(value < 2000 for value in hint_values) / max(1, len(hint_values)), 1
            ),
            "cache_hits": sum(1 for row in rows if row["hint_cache_hit"]),
        },
        "check": {
            "p50_ms": round(percentile(check_values, 0.50), 1),
            "p95_ms": round(percentile(check_values, 0.95), 1),
            "max_ms": round(max(check_values, default=0), 1),
            "under_2s_pct": round(
                100 * sum(value < 2000 for value in check_values) / max(1, len(check_values)), 1
            ),
            "verdicts": {
                verdict: sum(1 for row in rows if row["check_verdict"] == verdict)
                for verdict in ("solvable", "unsolvable_proven", "unknown_timeout")
            },
        },
        "rows": rows,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    print(json.dumps({key: summary[key] for key in ("positions", "target_ms", "hint", "check")}, ensure_ascii=False, indent=2))
    print("Écrit :", output.resolve())


if __name__ == "__main__":
    main()
