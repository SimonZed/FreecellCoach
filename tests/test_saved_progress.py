"""Tests for what must survive a restart, and for what a reset must erase.

Covers: preferences read from the database, the game in progress (resume,
unusable save, victory), the deals already won, the move from version 1.1.1
and the two resets.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import time

import pytest

import config
from app import create_app
from solver.fcsolve import available as fcsolve_available

needs_solver = pytest.mark.skipif(not fcsolve_available(), reason="fc-solve is required")


@pytest.fixture()
def launch(tmp_path):
    """Start the application on the same data, as many times as needed."""
    path = tmp_path / "user.db"
    shutil.copy2(config.SEED_DB_PATH, path)
    running = []

    def start(*, crash: bool = False):
        if running and not crash:
            running[-1].extensions["freecell_service"].shutdown()
        application = create_app(start_pool=False, db_path=path, seed_path=config.SEED_DB_PATH)
        application.testing = True
        running.append(application)
        return application.test_client()

    start.path = path
    yield start
    for application in running:
        application.extensions["freecell_service"].executor.shutdown(wait=True)


def _query(path, sql, *args):
    connection = sqlite3.connect(path)
    try:
        rows = connection.execute(sql, args).fetchall()
        connection.commit()
        return rows
    finally:
        connection.close()


def _wait_check(client, game_id):
    for _ in range(200):
        check = client.get(f"/api/check?game_id={game_id}").get_json()
        if check["status"] != "pending":
            return check
        time.sleep(0.02)
    raise AssertionError("the check never ended")


def _play(client, game, count):
    """Play the first moves of the solution."""
    for _ in range(count):
        hint = client.post("/api/hint", json={"game_id": game["game_id"], "level": "light"})
        assert hint.status_code == 200
        steps = client.get(f"/api/solution?game_id={game['game_id']}").get_json()["steps"]
        move = steps[0]["move"]
        response = client.post("/api/move", json={"game_id": game["game_id"], "move": move})
        assert response.status_code == 200, response.get_json()
        game = response.get_json()
    return game


COMPARED = (
    "state", "moves", "hints", "full_hints", "errors", "mode", "no_net", "auto_play",
    "can_undo", "can_redo", "journal", "last_safe_available", "proven_lost", "legal_moves",
)


def test_no_game_to_resume_on_first_launch(launch) -> None:
    assert launch().get("/api/game/current").get_json() == {"game": None}


@needs_solver
def test_game_resumes_after_a_crash(launch) -> None:
    client = launch()
    game = client.get("/api/deal/new?source=pool&level=2&auto_play=0").get_json()
    game = _play(client, game, 20)
    for _ in range(3):
        game = client.post("/api/undo", json={"game_id": game["game_id"]}).get_json()
    before = client.get(f"/api/game/{game['game_id']}").get_json()

    after_client = launch(crash=True)
    after = after_client.get("/api/game/current").get_json()["game"]
    assert after["game_id"] == before["game_id"]
    assert after["deal"]["id"] == before["deal"]["id"]
    for key in COMPARED:
        assert after[key] == before[key], key
    assert after["elapsed"] == pytest.approx(before["elapsed"], abs=1.5)

    # Redo then undo everything, down to the opening position.
    for expected in (18, 19, 20):
        redone = after_client.post("/api/redo", json={"game_id": after["game_id"]}).get_json()
        assert redone["moves"] == expected
    assert redone["can_redo"] is False
    for expected in range(19, -1, -1):
        undone = after_client.post("/api/undo", json={"game_id": after["game_id"]}).get_json()
        assert undone["moves"] == expected
    assert undone["can_undo"] is False

    # Still one game, still open: neither abandoned nor counted twice.
    assert _query(launch.path, "SELECT result FROM games") == [(None,)]
    assert after_client.get("/api/stats").get_json()["games"] == 0


@needs_solver
def test_time_while_closed_does_not_count(launch, monkeypatch) -> None:
    client = launch()
    game = client.get("/api/deal/new?source=pool&level=1").get_json()
    real = time.monotonic
    monkeypatch.setattr(time, "monotonic", lambda: real() + 100)
    client = launch()  # clean exit after 100 seconds of play
    monkeypatch.setattr(time, "monotonic", lambda: real() + 9000)
    resumed = client.get("/api/game/current").get_json()["game"]
    # The clock restarts from the saved time, whatever the time spent closed.
    assert resumed["game_id"] == game["game_id"]
    assert 100 <= resumed["elapsed"] < 110


@needs_solver
def test_lost_position_keeps_its_last_safe_move(launch) -> None:
    client = launch()
    game = client.get("/api/deal/new?source=pool&level=1&auto_play=0").get_json()
    service = client.application.extensions["freecell_service"]
    session = service.sessions[game["game_id"]]
    game = _play(client, game, 2)
    _wait_check(client, game["game_id"])
    safe_state = client.get(f"/api/game/{game['game_id']}").get_json()["state"]
    game = _play(client, game, 1)
    _wait_check(client, game["game_id"])
    # Pretend that the last move lost the game.
    with service.lock:
        session.last_safe = session.history[-1]
        session.proven_lost = True
        session.check = {"status": "unsolvable", "verdict": "unsolvable_proven", "alert": None}
        service._save(session)

    client = launch(crash=True)
    resumed = client.get("/api/game/current").get_json()["game"]
    assert resumed["proven_lost"] is True
    assert resumed["last_safe_available"] is True
    assert resumed["check"]["status"] == "unsolvable"
    back = client.post("/api/last-safe", json={"game_id": resumed["game_id"]}).get_json()
    assert back["state"] == safe_state


@pytest.mark.parametrize("damage", ["not json", "{}", "cards", "format"])
@needs_solver
def test_unusable_save_is_set_aside(launch, damage) -> None:
    client = launch()
    client.get("/api/deal/new?source=pool&level=1")
    text = _query(launch.path, "SELECT data FROM saved_game")[0][0]
    if damage == "cards":
        data = json.loads(text)
        data["snapshots"][0][0][0][0] = data["snapshots"][0][0][0][0][2:]
        damage = json.dumps(data)
    elif damage == "format":
        damage = json.dumps({**json.loads(text), "format": 99})
    client = launch()
    _query(launch.path, "UPDATE saved_game SET data = ?", damage)

    assert client.get("/api/game/current").get_json() == {"game": None}
    copy = launch.path.with_name("saved_game.bak.json")
    assert copy.read_text(encoding="utf-8") == damage
    assert _query(launch.path, "SELECT result FROM games") == [("abandoned",)]
    assert client.get("/api/deal/new?source=pool&level=1").status_code == 200


@needs_solver
def test_abandoned_game_is_not_resumed(launch) -> None:
    client = launch()
    game = client.get("/api/deal/new?source=pool&level=1").get_json()
    client.post("/api/abandon", json={"game_id": game["game_id"]})
    assert launch().get("/api/game/current").get_json() == {"game": None}


@needs_solver
def test_won_deal_never_returns(launch) -> None:
    client = launch()
    game = client.get("/api/deal/new?source=pool&level=5").get_json()
    deal = game["deal"]
    level_count = client.get("/api/pool").get_json()["counts"]["5"]
    for step in client.get(f"/api/solution?game_id={game['game_id']}").get_json()["steps"]:
        if game["finished"]:
            break
        move = client.get(f"/api/solution?game_id={game['game_id']}").get_json()["steps"][0]["move"]
        game = client.post(
            "/api/move", json={"game_id": game["game_id"], "move": move}
        ).get_json()
    assert game["finished"] == "won"
    assert _query(launch.path, "SELECT COUNT(*) FROM saved_game") == [(0,)]

    client = launch()  # merges the seed database again
    assert client.get("/api/game/current").get_json() == {"game": None}
    assert client.get("/api/pool").get_json()["counts"]["5"] == level_count - 1
    seen = {
        client.get("/api/deal/new?source=pool&level=5").get_json()["deal"]["id"]
        for _ in range(level_count * 2)
    }
    assert deal["id"] not in seen
    assert len(seen) == level_count - 1

    # It can still be asked for, and that does not put it back in the pool.
    if deal["source"] == "ms":
        again = client.get(f"/api/deal/new?source=ms&number={deal['number']}").get_json()
        assert again["deal"]["id"] == deal["id"]
    database = client.application.extensions["freecell_db"]
    row = database.get_deal(deal["id"])
    database.save_deal(
        **{
            key: row[key]
            for key in (
                "source", "number", "seed", "level", "difficulty_score", "min_freecells",
                "initial_state", "solution", "solver_stats", "solution_length",
            )
        }
    )
    assert database.get_deal(deal["id"])["in_pool"] == 0


def test_upgrade_retires_deals_already_won(launch) -> None:
    ids = [row[0] for row in _query(launch.path, "SELECT id FROM deals ORDER BY id LIMIT 3")]
    for deal_id, result in zip(ids, ("won", "lost", "abandoned")):
        _query(
            launch.path,
            "INSERT INTO games (deal_id, started_at, ended_at, result, level) "
            "VALUES (?, '2026-12-01', '2026-12-02', ?, 1)",
            deal_id,
            result,
        )
    client = launch()
    assert _query(
        launch.path,
        "SELECT in_pool, won_at FROM deals WHERE id IN (?, ?, ?) ORDER BY id",
        *ids,
    ) == [(0, "2026-12-02"), (1, None), (1, None)]
    assert client.get("/api/stats").get_json()["games"] == 3


def test_preferences_survive_and_reach_the_page(launch) -> None:
    client = launch()
    client.post("/api/settings", json={"theme": "dark", "tune": 3, "music": False})
    client = launch()
    page = client.get("/").get_data(as_text=True)
    assert '<html lang="en" data-theme="dark">' in page
    preferences = client.get("/api/settings").get_json()
    assert (preferences["theme"], preferences["tune"], preferences["music"]) == ("dark", 3, False)


def test_invalid_preferences_are_ignored(launch) -> None:
    client = launch()
    data = client.post(
        "/api/settings",
        json={"theme": '"><script>', "tune": 9, "music": "yes", "speed": True, "other": 1},
    ).get_json()
    assert data == client.post("/api/settings/reset").get_json()


@needs_solver
def test_reset_preferences_keeps_progress(launch) -> None:
    client = launch()
    client.post("/api/settings", json={"theme": "dark", "tune": 4})
    game = client.get("/api/deal/new?source=pool&level=1").get_json()
    client.post("/api/lessons/01-rules/complete")
    data = client.post("/api/settings/reset").get_json()
    assert (data["theme"], data["tune"], data["music"]) == ("light", 1, True)
    client = launch()
    assert client.get("/api/settings").get_json() == data
    assert client.get("/api/game/current").get_json()["game"]["game_id"] == game["game_id"]
    assert client.get("/api/stats").get_json()["lessons_completed"] == 1


@needs_solver
def test_reset_progress_keeps_preferences(launch) -> None:
    client = launch()
    client.post("/api/settings", json={"theme": "dark", "tune": 4})
    client.post("/api/lessons/01-rules/complete")
    client.get("/api/deal/new?source=ms&number=164")
    assert client.get("/api/deal/new?source=pool&level=1").status_code == 200
    _query(launch.path, "UPDATE deals SET in_pool = 0, won_at = 'x' WHERE id < 10")

    data = client.post("/api/progress/reset").get_json()
    assert data["starter_deals"] == 85
    assert [lesson["status"] for lesson in data["lessons"]][:2] == ["available", "locked"]
    stats = client.get("/api/stats").get_json()
    assert (stats["games"], stats["lessons_completed"], stats["recent"]) == (0, 0, [])
    for table in ("games", "moves", "saved_game"):
        assert _query(launch.path, f"SELECT COUNT(*) FROM {table}") == [(0,)]
    assert _query(launch.path, "SELECT COUNT(*), SUM(in_pool), COUNT(won_at) FROM deals") == [
        (85, 85, 0)
    ]
    assert client.get("/api/game/current").get_json() == {"game": None}
    preferences = client.get("/api/settings").get_json()
    assert (preferences["theme"], preferences["tune"]) == ("dark", 4)


@needs_solver
def test_reset_without_starter_deals_erases_nothing(launch, monkeypatch, tmp_path) -> None:
    client = launch()
    game = client.get("/api/deal/new?source=pool&level=1").get_json()
    service = client.application.extensions["freecell_service"]
    from game_service import ApiError

    with pytest.raises(ApiError):
        service.reset_progress(tmp_path / "missing.db")
    assert client.get("/api/game/current").get_json()["game"]["game_id"] == game["game_id"]
    assert client.get("/api/stats").get_json()["pool"]["1"] == 18


def test_pool_worker_restarts_while_the_old_one_is_busy(launch, monkeypatch) -> None:
    pool = launch().application.extensions["freecell_pool"]
    release = __import__("threading").Event()
    monkeypatch.setattr(pool, "generate_one", lambda **_: release.wait(10))
    pool.start()
    first = pool._thread
    pool._stop.set()
    pool.start()
    assert pool._thread is not first and pool.running
    release.set()
    first.join(5)
    assert not first.is_alive() and pool.running
    pool.stop()


@needs_solver
def test_solution_stays_valid_all_along_a_followed_game(launch) -> None:
    """The Solution button and the hints must work after any followed move."""
    client = launch()
    for level in (2, 4):
        game = client.get(f"/api/deal/new?source=pool&level={level}").get_json()
        for _ in range(200):
            if game["finished"]:
                break
            solution = client.get(f"/api/solution?game_id={game['game_id']}")
            assert solution.status_code == 200, solution.get_json()
            hint = client.post(
                "/api/hint", json={"game_id": game["game_id"], "level": "full"}
            ).get_json()
            step = solution.get_json()["steps"][0]["move"]
            assert all(hint["move"][key] == step[key] for key in ("source", "dest", "count"))
            response = client.post(
                "/api/move", json={"game_id": game["game_id"], "move": hint["move"]}
            )
            assert response.status_code == 200, response.get_json()
            game = response.get_json()
        assert game["finished"] == "won"
        assert game["errors"] == 0


@needs_solver
def test_saving_a_long_game_stays_fast(launch) -> None:
    client = launch()
    game = client.get("/api/deal/new?source=pool&level=1&auto_play=0").get_json()
    service = client.application.extensions["freecell_service"]
    session = service.sessions[game["game_id"]]
    game = _play(client, game, 1)
    # A history of 400 moves.
    for number in range(400):
        entry = {**session.entries[0], "n": number}
        session.entries.append(entry)
        session.player_moves.append({**session.player_moves[0], "n": number})
        session.history.append(session.snapshot())
    started = time.perf_counter()
    service._save(session)
    assert time.perf_counter() - started < 0.25
    assert len(_query(launch.path, "SELECT data FROM saved_game")[0][0]) < 1_000_000
