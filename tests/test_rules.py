"""Tests des règles : coups, supermove, auto-play, erreurs."""

from __future__ import annotations

import pytest

from engine.cards import Card
from engine.rules import (
    IllegalMove,
    Move,
    apply_move,
    auto_play_safe,
    can_stack,
    is_reverse,
    is_valid_sequence,
    legal_moves,
    movable_sequence_lengths,
    play_move,
    safe_for_foundation,
)
from engine.state import state_from_columns


def supermove_state():
    """Une séquence 8♥-7♣, une destination 9♠, une seule colonne vide.

    Quatre cellules occupées : capacité vers une colonne non vide = 2,
    capacité vers une colonne vide = 1 (la destination ne compte pas).
    """
    return state_from_columns(
        [
            ["8H", "7C"],
            ["9S"],
            [],
            ["2D"],
            ["3D"],
            ["4D"],
            ["5D"],
            ["6D"],
        ],
        freecells=["2C", "3C", "4C", "5C"],
    )


def test_sequence_rules() -> None:
    assert can_stack(Card.parse("8H"), Card.parse("9S"))
    assert not can_stack(Card.parse("8H"), Card.parse("9D"))
    assert not can_stack(Card.parse("8H"), Card.parse("9H"))
    assert is_valid_sequence([Card.parse("9S"), Card.parse("8H"), Card.parse("7C")])
    assert not is_valid_sequence([Card.parse("9S"), Card.parse("8S")])


def test_supermove_capacity_and_legality() -> None:
    state = supermove_state()
    assert state.supermove_capacity() == 2
    assert state.supermove_capacity(destination_is_empty=True) == 1
    assert movable_sequence_lengths(state, 0) == 2

    legal = apply_move(state, Move("column", 0, "column", 1, 2))
    assert legal.columns[1][-1] == Card.parse("7C")
    assert legal.columns[1][-2] == Card.parse("8H")

    with pytest.raises(IllegalMove):
        # Trop de cartes pour une destination vide.
        apply_move(state, Move("column", 0, "column", 2, 2))
    with pytest.raises(IllegalMove):
        # La carte de base 7♣ ne va pas sur le 9♠.
        apply_move(state, Move("column", 0, "column", 1, 1))
    with pytest.raises(IllegalMove):
        # Une colonne vide peut recevoir une carte, pas cinq.
        apply_move(state, Move("column", 0, "column", 2, 5))


def test_freecell_rules() -> None:
    state = supermove_state()
    # Les quatre cellules sont occupées.
    with pytest.raises(IllegalMove):
        apply_move(state, Move("column", 0, "freecell", 0, 1))
    state2 = state_from_columns([["AC"], [], [], [], [], [], [], []], freecells=[None, None, None, None])
    moved = apply_move(state2, Move("column", 0, "freecell", 1, 1))
    assert moved.freecells[1] == Card.parse("AC")
    assert not moved.columns[0]
    with pytest.raises(IllegalMove):
        apply_move(state2, Move("column", 0, "freecell", 0, 2))


def test_foundation_rules_and_auto_play() -> None:
    # Les fondations de trèfle attendent le 3♣, et les deux 2 rouges sont
    # déjà montés : la montée du 3♣ est sûre.
    state = state_from_columns(
        [["3C"], [], [], [], [], [], [], []],
        freecells=[None, None, None, None],
        foundations=[2, 2, 2, 0],
    )
    assert safe_for_foundation(state, Card.parse("3C"))
    state, moves = auto_play_safe(state)
    assert state.foundations == (3, 2, 2, 0)
    assert len(moves) == 1
    assert state.foundation_top(0) == Card.parse("3C")

    # Le 2♦ manque : le 3♣ n'est pas sûr.
    unsafe = state_from_columns(
        [["3C"], [], [], [], [], [], [], []],
        freecells=[None, None, None, None],
        foundations=[2, 1, 2, 0],
    )
    assert not safe_for_foundation(unsafe, Card.parse("3C"))
    after, moves = auto_play_safe(unsafe)
    assert after.foundations[0] == 2
    assert not moves


def test_auto_play_always_moves_aces_and_twos() -> None:
    state = state_from_columns(
        [["AS"], ["2D"], [], [], [], [], [], []],
        freecells=[None, None, None, None],
        foundations=[0, 1, 0, 0],
    )
    after, moves = auto_play_safe(state)
    assert after.foundations == (0, 2, 0, 1)
    assert len(moves) == 2


def test_legal_moves_include_foundation_and_freecell() -> None:
    state = state_from_columns(
        [["AC"], [], [], [], [], [], [], []],
        freecells=[None, None, None, None],
    )
    moves = legal_moves(state, include_foundations=True, collapse_empty=False)
    assert any(move.dest == "foundation" for move in moves)
    assert any(move.dest == "freecell" for move in moves)
    assert len([move for move in moves if move.dest == "freecell"]) == 4
    collapsed = legal_moves(state, include_foundations=True, collapse_empty=True)
    assert len([move for move in collapsed if move.dest == "freecell"]) == 1


def test_play_move_and_reverse_detection() -> None:
    state = state_from_columns(
        [["AC"], [], [], [], [], [], [], []],
        freecells=[None, None, None, None],
    )
    move = Move("column", 0, "freecell", 0, 1)
    after, autos = play_move(state, move, auto_play=False)
    assert after.freecells[0] == Card.parse("AC")
    reverse = Move("freecell", 0, "column", 0, 1)
    assert is_reverse(move, reverse)
    assert not is_reverse(move, Move("freecell", 0, "column", 1, 1))


def test_decompose_supermove() -> None:
    from engine.rules import decompose_supermove

    state = supermove_state()
    move = Move("column", 0, "column", 1, 2)
    units = decompose_supermove(state, move)
    assert all(unit.count == 1 for unit in units)
    current = state
    for unit in units:
        current = apply_move(current, unit)
    assert current.columns[1][-2:] == (Card.parse("8H"), Card.parse("7C"))
