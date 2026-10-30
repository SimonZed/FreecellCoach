"""Tests du coach : analyse, plan, explications, indices et erreurs."""

from __future__ import annotations

from coach.analyzer import analyze
from coach.explainer import build_hint, explain_move, explain_solution
from coach.mistakes import detect_mistakes, solvability_alert, solvability_verdict
from coach.plan import build_plan
from coach.summary import build_summary
from engine.cards import Card
from engine.deals import Deal
from engine.rules import Move, apply_move
from engine.state import state_from_columns
import pytest

from game_service import GameService
from solver import solve
from solver.fcsolve import available as fcsolve_available
from solver.solver import SolveResult

requires_fcsolve = pytest.mark.skipif(
    not fcsolve_available(),
    reason="fc-solve est requis pour produire une solution complète de référence.",
)


def test_analysis_positions_and_capacity() -> None:
    state = Deal.from_ms(2).initial_state()
    report = analyze(state)
    assert len(report.columns) == 8
    assert len(report.aces) == 4
    assert len(report.twos) == 4
    assert report.supermove == 5
    assert report.empty_freecells == [0, 1, 2, 3]
    assert report.empty_columns == []
    assert all(spot.location == "column" for spot in report.buried_low)
    assert report.board_pressure >= 0


def test_plan_is_short_and_prioritized() -> None:
    state = Deal.from_ms(2).initial_state()
    plan = build_plan(state)
    assert 3 <= len(plan["points"]) <= 6
    assert plan["summary"]
    assert any(point["kind"] == "low_card" for point in plan["points"])
    assert all(point["text"] for point in plan["points"])
    assert plan["analysis"]["supermove"] == 5


@requires_fcsolve
def test_solution_moves_all_have_labels() -> None:
    state = Deal.from_ms(2).initial_state()
    result = solve(state, time_limit=10)
    assert result.status == "solved"
    steps = explain_solution(state, result.solution)
    assert len(steps) == len(result.solution)
    assert all(step["labels"] for step in steps)
    assert any("FONDATION" in step["labels"] for step in steps)
    assert all(step["text"] for step in steps)


@requires_fcsolve
def test_hint_levels() -> None:
    state = Deal.from_ms(2).initial_state()
    result = solve(state, time_limit=10)
    light = build_hint(state, result.solution, "light")
    medium = build_hint(state, result.solution, "medium")
    full = build_hint(state, result.solution, "full")
    assert light["available"]
    assert medium["available"]
    assert full["available"]
    assert light["level"] == "light"
    assert light["text"].startswith("Regardez")
    assert light["labels"] == []
    assert light.get("explanation") is None
    assert light.get("move") is None
    assert medium["labels"] and medium["principle"]
    assert full["text"].startswith("Déplacez")
    assert full["move"]["source"] in ("column", "freecell")
    assert "il dégage la suite sans progresser tout de suite" not in full["text"].lower()
    assert "Prépare" in full["text"]


def test_preparation_explains_the_concrete_next_goal() -> None:
    from engine.rules import apply_move

    before = state_from_columns([["9S", "7S"], ["2D", "8S"], [], [], [], [], [], []])
    move = Move("column", 0, "column", 2, 1)
    after = apply_move(before, move)
    next_move = Move("column", 1, "freecell", 0, 1)
    explanation = explain_move(before, move, after, index=0, next_move=next_move)
    assert "PREPARATION" in explanation.labels
    assert "libération du 2♦" in explanation.text
    assert "coup 1" not in explanation.text.lower()


def test_preparation_scans_past_a_simple_freecell_move() -> None:
    from engine.rules import apply_move

    before = state_from_columns(
        [["9S", "7S"], ["2D", "8S", "7H"], [], [], ["8C"], [], [], []]
    )
    prep = Move("column", 0, "column", 2, 1)
    after_prep = apply_move(before, prep)
    simple = Move("column", 1, "column", 4, 1)  # 7H sur 8C, aucun gain
    gain = Move("column", 1, "freecell", 0, 1)  # libère le 2D
    explanation = explain_move(
        before,
        prep,
        after_prep,
        index=0,
        following_moves=[simple, gain],
    )
    assert "PREPARATION" in explanation.labels
    assert "libération du 2♦" in explanation.text
    assert "mise à l'écart" not in explanation.text


def test_preparation_falls_back_after_five_moves_without_gain() -> None:
    from engine.rules import apply_move

    before = state_from_columns([["9S", "7S"], ["2D", "8S"], [], [], [], [], [], []])
    move = Move("column", 0, "column", 2, 1)
    after = apply_move(before, move)
    explanation = explain_move(before, move, after, index=0, following_moves=[])
    assert "PREPARATION" in explanation.labels
    assert explanation.text == "Prépare une manœuvre en plusieurs coups."


def test_libere_carte_basse_describes_the_discovered_card() -> None:
    from engine.rules import apply_move

    state = state_from_columns([["2D", "8S"], [], [], [], [], [], [], []])
    move = Move("column", 0, "freecell", 0, 1)
    after = apply_move(state, move)
    explanation = explain_move(state, move, after)
    assert "LIBERE_CARTE_BASSE" in explanation.labels
    assert "2♦" in explanation.text
    assert "8♠" not in explanation.text


def test_libere_carte_basse_when_the_moved_card_is_low() -> None:
    from engine.rules import apply_move

    state = state_from_columns([["AC", "2C"], [], [], [], [], [], [], []])
    move = Move("column", 0, "freecell", 0, 1)
    after = apply_move(state, move)
    explanation = explain_move(state, move, after)
    assert "LIBERE_CARTE_BASSE" in explanation.labels
    assert explanation.text == "Met le 2♣ à l'abri en attendant l'A♣."


def test_preparation_cell_gain_uses_recuperation_wording() -> None:
    from engine.rules import apply_move

    state = state_from_columns(
        [["9S", "7S"], [], [], [], [], [], [], []],
        freecells=["5C", None, None, None],
    )
    prep = Move("column", 0, "column", 1, 1)
    after = apply_move(state, prep)
    future = Move("freecell", 0, "column", 2, 1)
    explanation = explain_move(state, prep, after, following_moves=[future])
    assert "PREPARATION" in explanation.labels
    assert "récupération d'une cellule" in explanation.text
    assert "libération d'une cellule libre" not in explanation.text


def test_no_old_preparation_wording_anywhere() -> None:
    old = "il dégage la suite sans progresser tout de suite"
    state = Deal.from_ms(2).initial_state()
    result = solve(state, time_limit=10)
    steps = explain_solution(state, result.solution)
    hints = [build_hint(state, result.solution, level) for level in ("light", "medium", "full")]
    texts: list[str] = []
    for step in steps:
        texts.extend([step.get("title", ""), step.get("text", "")])
    for hint in hints:
        texts.extend([hint.get("text", ""), hint.get("principle", "")])
        if hint.get("explanation"):
            texts.extend(
                [hint["explanation"].get("title", ""), hint["explanation"].get("text", "")]
            )
    assert all(old not in (text or "").lower() for text in texts)


def test_reverse_and_freecell_mistakes() -> None:
    state = state_from_columns([["AC"], [], [], [], [], [], [], []], freecells=[None, None, None, None])
    first = Move("column", 0, "freecell", 0, 1)
    after_first = apply_move(state, first)
    reverse = Move("freecell", 0, "column", 0, 1)
    after_reverse = apply_move(after_first, reverse)
    alerts = detect_mistakes(
        after_first,
        reverse,
        after_reverse,
        previous_move=first,
    )
    assert any(alert["type"] == "WASTED_REVERSE" for alert in alerts)

    state2 = state_from_columns([["6S"], ["7H"], [], [], [], [], [], []])
    freecell_move = Move("column", 0, "freecell", 0, 1)
    after2 = apply_move(state2, freecell_move)
    alerts2 = detect_mistakes(state2, freecell_move, after2)
    assert any(alert["type"] == "WASTED_FREECELL" for alert in alerts2)
    assert detect_mistakes(
        state2,
        freecell_move,
        after2,
        expected_move=freecell_move,
    ) == []


def test_solvability_alert_only_blocks_on_proven_unsolvable() -> None:
    unsolvable = SolveResult(status="unsolvable", message="Aucune solution")
    alert = solvability_alert(unsolvable)
    assert alert is not None
    assert alert["severity"] == "danger"
    assert alert["type"] == "POINT_OF_NO_RETURN"
    assert solvability_alert(SolveResult(status="solved")) is None

    uncertain = solvability_alert(SolveResult(status="timeout", message="Délai"))
    assert uncertain is not None
    assert uncertain["severity"] == "info"
    assert uncertain["type"] == "ANALYSE_INCERTAINE"
    assert uncertain["discrete"] is True
    assert uncertain["title"] == "Analyse incertaine"

    limited = solvability_alert(SolveResult(status="limit", message="Limite"))
    assert limited is not None
    assert limited["severity"] == "info"
    assert limited["discrete"] is True
    assert solvability_verdict(SolveResult(status="solved")) == "solvable"
    assert solvability_verdict(unsolvable) == "unsolvable_proven"
    assert solvability_verdict(SolveResult(status="timeout")) == "unknown_timeout"


def test_summary_moments() -> None:
    entries = [
        {
            "n": 1,
            "labels": ["LIBERE_CARTE_BASSE"],
            "text": "Libère un As.",
            "is_error": False,
        },
        {
            "n": 2,
            "labels": ["PREPARATION"],
            "text": "Coup de préparation.",
            "is_error": True,
            "severity": "warning",
            "error_type": "CELL_COST",
        },
    ]
    errors = [{"type": "CELL_COST", "severity": "warning", "text": "Coût", "move_n": 2}]
    summary = build_summary(
        won=False,
        moves=2,
        solution_length=3,
        elapsed=75,
        hints=1,
        full_hints=0,
        errors=errors,
        entries=entries,
        level=2,
        proven_lost=False,
    )
    assert summary["stats"]["time"] == "1:15"
    assert summary["moments"]["best"]["n"] == 1
    assert summary["moments"]["worst"]["n"] == 2
    assert summary["errors_by_type"]["CELL_COST"] == 1


def test_freecell_indices_are_adapted_to_real_gaps() -> None:
    state = state_from_columns(
        [["3C"], [], [], [], [], [], [], []],
        freecells=[None, "AC", "2D", None],
    )
    source_move = Move("freecell", 0, "column", 0, 1)
    adapted = GameService._adapt_freecell_move(state, source_move)
    assert adapted.source_index == 1
    assert state.freecells[adapted.source_index] == Card.parse("AC")

    destination_move = Move("column", 0, "freecell", 3, 1)
    adapted_destination = GameService._adapt_freecell_move(state, destination_move)
    assert adapted_destination.dest_index == 0


def test_analyzer_detects_buried_low_card() -> None:
    state = state_from_columns(
        [["AH", "7C", "KS"], ["2D"], [], [], [], [], [], []]
    )
    report = analyze(state)
    ace = next(spot for spot in report.low_cards if spot.card == Card.parse("AH"))
    assert ace.depth == 2
    assert ace.location == "column"
    assert ace.column == 0
    assert any(spot.card == Card.parse("AH") for spot in report.buried_low)
