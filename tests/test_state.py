"""Tests for cards, immutable state and the canonical hash."""

from __future__ import annotations

import pytest

from engine.cards import Card, parse_cards
from engine.state import State, state_from_columns
from solver.fcsolve import state_to_board


def test_card_encoding_and_parsing() -> None:
    ace_of_spades = Card.parse("AS")
    assert ace_of_spades.rank == 1
    assert ace_of_spades.suit == 3
    assert ace_of_spades.code == "AS"
    assert ace_of_spades.color == "black"
    assert not ace_of_spades.is_red

    ten_of_hearts = Card.parse("TH")
    assert ten_of_hearts.rank == 10
    assert ten_of_hearts.suit == 2
    assert ten_of_hearts.is_red
    assert ten_of_hearts.code == "TH"
    assert ten_of_hearts.symbol == "10♥"

    assert Card.parse("10D") == Card.make(10, 1)
    assert Card.parse("j♠") == Card.make(11, 3)


def test_parse_cards_and_invalid_card() -> None:
    cards = parse_cards("AC, 10D TH")
    assert [card.code for card in cards] == ["AC", "TD", "TH"]
    with pytest.raises(ValueError):
        Card.parse("ZZ")
    with pytest.raises(ValueError):
        Card(52)


def test_canonical_hash_ignores_column_and_freecell_order() -> None:
    columns = [
        ["AC", "2D"],
        ["3H"],
        ["4S", "5C"],
        [],
        ["6D"],
        ["7H"],
        ["8S"],
        ["9C"],
    ]
    state_a = state_from_columns(columns, freecells=["TD", None, "JH", None])
    state_b = state_from_columns(
        list(reversed(columns)),
        freecells=["JH", None, "TD", None],
    )
    assert state_a.canonical_key() == state_b.canonical_key()
    assert state_a.canonical_hash() == state_b.canonical_hash()

    state_c = state_from_columns(columns, freecells=[None, None, "TD", None])
    assert state_a.canonical_key() != state_c.canonical_key()


def test_state_roundtrip_text_and_position_code() -> None:
    state = state_from_columns(
        [["AC", "2D"], ["3H"], [], [], [], [], [], []],
        freecells=["TD", None, None, None],
        foundations=[0, 0, 0, 0],
    )
    assert State.from_text(state.to_text()) == state
    assert State.from_position_code(state.position_code()) == state
    assert State.from_dict(state.to_dict()) == state


def test_ace_of_clubs_is_serialized_everywhere() -> None:
    """The ace of clubs has code 0 and must not be mistaken for an empty slot."""
    assert Card.parse("AC")

    on_foundation = state_from_columns([[] for _ in range(8)], foundations=[1, 1, 1, 1])
    assert on_foundation.to_dict()["foundation_top"] == ["AC", "AD", "AH", "AS"]

    in_freecell = state_from_columns(
        [[] for _ in range(8)],
        freecells=["AC", None, None, None],
    )
    assert in_freecell.to_dict()["freecells"] == ["AC", None, None, None]
    assert State.from_dict(in_freecell.to_dict()) == in_freecell
    assert "Freecells: AC" in state_to_board(in_freecell)


def test_supermove_capacity_formula() -> None:
    # One occupied free cell, two empty columns: (1+3)*2^2 = 16.
    state = state_from_columns(
        [["AC"], ["2D"], [], [], ["3H"], ["4S"], ["5C"], ["6D"]],
        freecells=["7H", None, None, None],
    )
    assert state.supermove_capacity() == 16
    assert state.supermove_capacity(destination_is_empty=True) == 8
    # With no empty column: 1 + empty cells.
    state2 = state_from_columns(
        [["AC"], ["2D"], ["3H"], ["4S"], ["5C"], ["6D"], ["7H"], ["8S"]],
        freecells=[None, None, None, None],
    )
    assert state2.supermove_capacity() == 5
    assert state2.supermove_capacity(destination_is_empty=True) == 5


def test_state_rejects_duplicate_cards() -> None:
    with pytest.raises(ValueError):
        state_from_columns([["AC"], ["AC"], [], [], [], [], [], []])


def test_deal_state_orientation() -> None:
    from engine.deals import Deal

    deal = Deal.from_ms(1)
    state = deal.initial_state()
    # The first card dealt is at the bottom of the first column.
    assert state.columns[0][0] == Card.parse("JD")
    assert len(state.columns[0]) == 7
    assert len(state.columns[4]) == 6
