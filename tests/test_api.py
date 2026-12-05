"""Integration tests for the Flask API and a complete game."""

from __future__ import annotations

import json

from engine.deals import Deal


def start_ms_game(client, auto_play: bool = False, no_net: bool = True, number: int = 2):
    response = client.get(
        f"/api/deal/new?source=ms&number={number}"
        f"&auto_play={1 if auto_play else 0}&no_net={1 if no_net else 0}"
    )
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()


def test_home_and_assets(client) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "FreeCell Coach" in response.get_data(as_text=True)
    assert client.get("/static/cards/AS.svg").status_code == 200
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json()["version"] == "1.1.0"


def test_new_game_and_state(client) -> None:
    data = start_ms_game(client)
    assert data["game_id"]
    assert data["deal"]["number"] == 2
    assert data["state"]["won"] is False
    assert len(data["legal_moves"]) > 0
    assert data["plan"]["points"]
    assert data["check"]["status"] == "skipped"
    state_response = client.get(f"/api/game/{data['game_id']}?plan=1")
    assert state_response.status_code == 200
    assert state_response.get_json()["game_id"] == data["game_id"]


def test_no_net_flag_is_parsed(client) -> None:
    data = start_ms_game(client, auto_play=False, no_net=False)
    assert data["no_net"] is False
    assert data["check"]["status"] == "solved"
    assert data["check"]["verdict"] == "solvable"


def test_variant_with_one_freecell(client) -> None:
    response = client.get("/api/deal/new?source=ms&number=2&cells=1&auto_play=0&no_net=1")
    assert response.status_code == 200, response.get_data(as_text=True)
    data = response.get_json()
    assert data["deal"]["variant"] is True
    assert data["deal"]["freecells_count"] == 1
    assert len(data["state"]["freecells"]) == 1
    assert data["deal"]["solution_length"] is None

    refused = client.get("/api/deal/new?source=ms&number=2&cells=0&auto_play=0&no_net=1")
    assert refused.status_code == 422
    assert "needs at least" in refused.get_json()["error"].lower()


def test_hint_full_and_invalid_move(client) -> None:
    data = start_ms_game(client)
    game_id = data["game_id"]
    hint = client.post("/api/hint", json={"game_id": game_id, "level": "full"}).get_json()
    assert hint["available"] is True
    assert hint["labels"]
    assert hint["text"]
    assert hint["move"]
    assert hint["latency_ms"] >= 0
    assert isinstance(hint["cache_hit"], bool)

    invalid = client.post(
        "/api/move",
        json={
            "game_id": game_id,
            "move": {"source": "column", "source_index": 0, "dest": "column", "dest_index": 0, "count": 1},
        },
    )
    assert invalid.status_code == 422


def test_ms2_played_with_full_hints_has_zero_errors(client, monkeypatch) -> None:
    service = client.application.extensions["freecell_service"]
    monkeypatch.setattr(service, "_schedule_check", lambda session: None)
    data = start_ms_game(client, auto_play=False, no_net=False)
    game_id = data["game_id"]

    for _ in range(300):
        if data.get("won"):
            break
        hint = client.post(
            "/api/hint", json={"game_id": game_id, "level": "full"}
        ).get_json()
        assert hint["available"] is True, hint
        assert hint["move"]
        response = client.post(
            "/api/move", json={"game_id": game_id, "move": hint["move"]}
        )
        assert response.status_code == 200, response.get_data(as_text=True)
        data = response.get_json()
        assert data["errors"] == 0, data.get("alerts")

    assert data.get("won") is True
    assert data["errors"] == 0
    assert data["summary"]["stats"]["errors"] == 0
    assert data["full_hints"] >= 1
    old = "it clears the way without progressing right away"
    assert all(old not in entry["text"].lower() for entry in data["journal"])
    assert old not in json.dumps(data["summary"], ensure_ascii=False).lower()
    preparations = [
        entry for entry in data["journal"] if "PREPARATION" in entry["labels"]
    ]
    assert preparations
    assert all("setting aside" not in entry["text"].lower() for entry in preparations)


def test_undo_redo_restart(client) -> None:
    data = start_ms_game(client)
    game_id = data["game_id"]
    move = data["legal_moves"][0]
    played = client.post(
        "/api/move",
        json={"game_id": game_id, "move": {key: move[key] for key in ("source", "source_index", "dest", "dest_index", "count")}},
    ).get_json()
    assert played["moves"] == 1

    undone = client.post("/api/undo", json={"game_id": game_id}).get_json()
    assert undone["moves"] == 0
    assert undone["can_redo"] is True

    redone = client.post("/api/redo", json={"game_id": game_id}).get_json()
    assert redone["moves"] == 1

    restarted = client.post("/api/restart", json={"game_id": game_id}).get_json()
    assert restarted["moves"] == 0
    assert restarted["hints"] == 0


def test_replay_entire_stored_solution(client, prepared_deal) -> None:
    solution = json.loads(prepared_deal["solution"])
    data = start_ms_game(client, auto_play=False, no_net=True)
    game_id = data["game_id"]
    for index, move in enumerate(solution):
        response = client.post("/api/move", json={"game_id": game_id, "move": move})
        assert response.status_code == 200, f"Coup {index + 1}: {response.get_data(as_text=True)}"
        data = response.get_json()
    assert data["finished"] == "won", data.get("message")
    assert data["summary"]["result"] == "won"
    assert data["state"]["foundations"] == [13, 13, 13, 13]
    assert data["moves"] == len(solution)


def test_solution_endpoint(client, prepared_deal) -> None:
    response = client.get(f"/api/solution/{prepared_deal['id']}")
    assert response.status_code == 200
    data = response.get_json()
    assert data["available"] is True
    assert data["count"] > 0
    assert all(step["labels"] for step in data["steps"])


def test_check_unknown_and_known_unsolvable(client) -> None:
    state = Deal.from_ms(11982).initial_state()
    response = client.post("/api/check", json={"state": state.to_dict()})
    assert response.status_code == 200
    data = response.get_json()
    assert data["verdict"] in ("unsolvable_proven", "unknown_timeout")
    if data["verdict"] == "unsolvable_proven":
        assert data["certain"] is True
        assert data["solvable"] is False


def test_check_solvable_verdict(client) -> None:
    state = Deal.from_ms(2).initial_state()
    response = client.post("/api/check", json={"state": state.to_dict()})
    assert response.status_code == 200
    data = response.get_json()
    assert data["verdict"] == "solvable"
    assert data["solvable"] is True
    assert data["certain"] is True
    assert data["latency_ms"] >= 0


def test_check_timeout_verdict(client, monkeypatch) -> None:
    from solver.solver import SolveResult

    monkeypatch.setattr(
        "app.solve",
        lambda state, time_limit: SolveResult(status="timeout", message="Simulated timeout"),
    )
    state = Deal.from_ms(2).initial_state()
    response = client.post("/api/check", json={"state": state.to_dict()})
    assert response.status_code == 200
    data = response.get_json()
    assert data["verdict"] == "unknown_timeout"
    assert data["certain"] is False
    assert data["solvable"] is False


def test_known_unsolvable_deal_rejected(client) -> None:
    response = client.get("/api/deal/new?source=ms&number=11982")
    assert response.status_code == 422
    assert "unsolvable" in response.get_json()["error"].lower()


def test_import_game_from_full_state(client) -> None:
    state = Deal.from_ms(2).initial_state()
    pool_before = client.get("/api/pool").get_json()["counts"]
    response = client.post(
        "/api/game/import",
        json={"state_text": state.to_text(), "auto_play": 0, "no_net": 0},
    )
    assert response.status_code == 200, response.get_data(as_text=True)
    data = response.get_json()
    assert data["deal"]["imported"] is True
    assert data["deal"]["label"] == "Imported position"
    assert data["deal"]["source_label"] == "Imported"
    assert data["deal"]["difficulty"]["label"] == "Imported"
    assert data["check"]["status"] == "solved"
    assert data["check"]["verdict"] == "solvable"
    assert data["state"]["columns"] == state.to_dict()["columns"]
    assert data["state"]["freecells"] == state.to_dict()["freecells"]
    assert data["state"]["foundations"] == state.to_dict()["foundations"]
    pool_after = client.get("/api/pool").get_json()["counts"]
    assert pool_after == pool_before


def test_import_unsolvable_state_is_rejected_even_with_force(client) -> None:
    state = Deal.from_ms(11982).initial_state()
    response = client.post(
        "/api/game/import",
        json={"state_text": state.to_text(), "auto_play": 0, "no_net": 1, "allow_uncertain": 1},
    )
    assert response.status_code == 422
    assert "unsolvable" in response.get_json()["error"].lower()


def _force_unknown_timeout(monkeypatch) -> None:
    from solver.solver import SolveResult

    monkeypatch.setattr(
        "game_service.solve",
        lambda state, time_limit: SolveResult(status="timeout", message="Simulated timeout"),
    )


def _import_payload(state, **extra):
    return {"state_text": state.to_text(), "auto_play": 0, "no_net": 0, **extra}


def _start_uncertain_game(client, monkeypatch):
    _force_unknown_timeout(monkeypatch)
    state = Deal.from_ms(3).initial_state()
    response = client.post(
        "/api/game/import", json=_import_payload(state, allow_uncertain=1)
    )
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()


def test_import_unknown_timeout_requires_confirmation(client, monkeypatch) -> None:
    _force_unknown_timeout(monkeypatch)
    state = Deal.from_ms(3).initial_state()
    response = client.post("/api/game/import", json=_import_payload(state))
    assert response.status_code == 200
    data = response.get_json()
    assert data["needs_confirmation"] is True
    assert data["verdict"] == "unknown_timeout"
    assert data["detail"] == "unknown_timeout"
    assert "game_id" not in data
    assert "proof of unsolvability" in data["message"]


def test_import_unknown_timeout_starts_after_confirmation(client, monkeypatch) -> None:
    data = _start_uncertain_game(client, monkeypatch)
    assert data["game_id"]
    assert data["deal"]["imported"] is True
    assert data["deal"]["uncertain_import"] is True
    assert data["deal"]["label"].lower().startswith("imported position")
    assert data["deal"]["solution_length"] is None
    assert data["check"]["status"] == "timeout"
    assert data["check"]["verdict"] == "unknown_timeout"


def test_uncertain_import_has_no_point_of_no_return_alert(client, monkeypatch) -> None:
    data = _start_uncertain_game(client, monkeypatch)
    check = client.get(f"/api/check?game_id={data['game_id']}").get_json()
    assert check["verdict"] == "unknown_timeout"
    assert check["proven_lost"] is False
    assert check["last_safe_available"] is False
    assert check["alert"]["severity"] == "info"
    assert check["alert"]["type"] == "ANALYSE_INCERTAINE"


def test_import_incomplete_state_is_rejected(client) -> None:
    from engine.state import state_from_columns

    state = state_from_columns([["AC"], [], [], [], [], [], [], []])
    response = client.post(
        "/api/game/import",
        json={"state_text": state.to_text(), "auto_play": 0, "no_net": 1},
    )
    assert response.status_code == 422
    assert "incomplete" in response.get_json()["error"].lower()


def test_import_variant_state(client) -> None:
    state = Deal.from_ms(2).initial_state(freecells_count=2)
    response = client.post(
        "/api/game/import",
        json={"state_text": state.position_code(), "auto_play": 0, "no_net": 1},
    )
    assert response.status_code == 200, response.get_data(as_text=True)
    data = response.get_json()
    assert data["deal"]["freecells_count"] == 2
    assert data["deal"]["variant"] is True
    assert len(data["state"]["freecells"]) == 2


def test_position_import_export(client) -> None:
    state = Deal.from_ms(2).initial_state()
    response = client.post("/api/position/import", json={"state_text": state.to_text()})
    assert response.status_code == 200
    data = response.get_json()
    assert data["analysis"]["supermove"] == state.supermove_capacity()
    assert data["plan"]["points"]
    exported = client.post("/api/position/export", json={"state_text": state.to_text()})
    assert exported.status_code == 200
    assert exported.get_json()["position_code"] == state.position_code()


def test_stats_and_lessons(client) -> None:
    stats = client.get("/api/stats")
    assert stats.status_code == 200
    assert "suggested_level" in stats.get_json()

    lessons = client.get("/api/lessons").get_json()["lessons"]
    assert len(lessons) == 9
    assert lessons[0]["status"] in ("available", "completed")
    response = client.post("/api/lessons/01-rules/submit", json={"answers": [0, 2]})
    assert response.status_code == 200
    result = response.get_json()
    assert result["passed"] is True
    assert result["lessons"][1]["status"] == "available"


def test_settings_roundtrip(client) -> None:
    response = client.get("/api/settings")
    assert response.status_code == 200
    posted = client.post(
        "/api/settings",
        json={"theme": "dark", "animations": False, "speed": 1.5},
    )
    assert posted.status_code == 200
    data = client.get("/api/settings").get_json()
    assert data["theme"] == "dark"
    assert data["animations"] is False
    assert data["speed"] == 1.5
