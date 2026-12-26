"""Coach tests: analysis, plan, explanations, hints and mistakes."""

from __future__ import annotations

from coach.analyzer import analyze
from coach.explainer import build_hint, explain_move, explain_solution
from coach.mistakes import detect_mistakes, solvability_alert, solvability_verdict
from coach.plan import build_plan
from coach.summary import build_summary
from engine.cards import Card
from engine.deals import Deal
from engine.rules import Move, apply_move, transpose_moves
from engine.state import state_from_columns
import pytest

from solver import solve
from solver.fcsolve import available as fcsolve_available
from solver.solver import SolveResult

requires_fcsolve = pytest.mark.skipif(
    not fcsolve_available(),
    reason="fc-solve is required to produce a complete reference solution.",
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
    assert light["text"].startswith("Look at")
    assert light["labels"] == []
    assert light.get("explanation") is None
    assert light.get("move") is None
    assert medium["labels"] and medium["principle"]
    assert full["text"].startswith("Move ")
    assert full["move"]["source"] in ("column", "freecell")
    assert "it clears the way without progressing right away" not in full["text"].lower()
    assert "Prepares" in full["text"]


def test_preparation_explains_the_concrete_next_goal() -> None:
    from engine.rules import apply_move

    before = state_from_columns([["9S", "7S"], ["2D", "8S"], [], [], [], [], [], []])
    move = Move("column", 0, "column", 2, 1)
    after = apply_move(before, move)
    next_move = Move("column", 1, "freecell", 0, 1)
    explanation = explain_move(before, move, after, index=0, next_move=next_move)
    assert "PREPARATION" in explanation.labels
    assert "freeing the 2♦" in explanation.text
    assert "move 1" not in explanation.text.lower()


def test_preparation_scans_past_a_simple_freecell_move() -> None:
    from engine.rules import apply_move

    before = state_from_columns(
        [["9S", "7S"], ["2D", "8S", "7H"], [], [], ["8C"], [], [], []]
    )
    prep = Move("column", 0, "column", 2, 1)
    after_prep = apply_move(before, prep)
    simple = Move("column", 1, "column", 4, 1)  # 7H on 8C, no gain
    gain = Move("column", 1, "freecell", 0, 1)  # frees the 2D
    explanation = explain_move(
        before,
        prep,
        after_prep,
        index=0,
        following_moves=[simple, gain],
    )
    assert "PREPARATION" in explanation.labels
    assert "freeing the 2♦" in explanation.text
    assert "setting aside" not in explanation.text


def test_preparation_falls_back_after_five_moves_without_gain() -> None:
    from engine.rules import apply_move

    before = state_from_columns([["9S", "7S"], ["2D", "8S"], [], [], [], [], [], []])
    move = Move("column", 0, "column", 2, 1)
    after = apply_move(before, move)
    explanation = explain_move(before, move, after, index=0, following_moves=[])
    assert "PREPARATION" in explanation.labels
    assert explanation.text == "Sets up a multi-move maneuver."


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
    assert explanation.text == "Tucks the 2♣ away while waiting for the A♣."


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
    assert "recovering a free cell" in explanation.text
    assert "freeing a free cell" not in explanation.text


def test_no_old_preparation_wording_anywhere() -> None:
    old = "it clears the way without progressing right away"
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
    unsolvable = SolveResult(status="unsolvable", message="No solution")
    alert = solvability_alert(unsolvable)
    assert alert is not None
    assert alert["severity"] == "danger"
    assert alert["type"] == "POINT_OF_NO_RETURN"
    assert solvability_alert(SolveResult(status="solved")) is None

    uncertain = solvability_alert(SolveResult(status="timeout", message="Timeout"))
    assert uncertain is not None
    assert uncertain["severity"] == "info"
    assert uncertain["type"] == "ANALYSE_INCERTAINE"
    assert uncertain["discrete"] is True
    assert uncertain["title"] == "Uncertain analysis"

    limited = solvability_alert(SolveResult(status="limit", message="Limit"))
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
            "text": "Frees an Ace.",
            "is_error": False,
        },
        {
            "n": 2,
            "labels": ["PREPARATION"],
            "text": "Preparation move.",
            "is_error": True,
            "severity": "warning",
            "error_type": "CELL_COST",
        },
    ]
    errors = [{"type": "CELL_COST", "severity": "warning", "text": "Cost", "move_n": 2}]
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


def test_solution_is_transposed_to_the_real_position() -> None:
    """Same cards, but other free cells and other columns than the solver's."""
    start = state_from_columns(
        [["3C"], ["7H", "6S"], [], [], [], [], [], []],
        freecells=["AC", "2D", None, None],
    )
    target = state_from_columns(
        [["7H", "6S"], [], ["3C"], [], [], [], [], []],
        freecells=[None, "2D", None, "AC"],
    )
    moves = [
        Move("freecell", 0, "foundation", 0, 1),
        Move("column", 0, "freecell", 2, 1),
        Move("column", 1, "column", 0, 2),
    ]
    first, second, third = transpose_moves(moves, start, target)
    assert target.freecells[first.source_index] == Card.parse("AC")
    assert (second.source_index, second.dest_index) == (2, 0)
    assert (third.source_index, third.dest_index) == (0, 2)
    for move in moves:
        start = apply_move(start, move)
    for move in (first, second, third):
        target = apply_move(target, move)
    assert start.canonical_key() == target.canonical_key()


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
