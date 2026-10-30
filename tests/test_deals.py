"""Tests du générateur de donnes Microsoft et aléatoire."""

from __future__ import annotations

import pytest

from engine.deals import (
    Deal,
    KNOWN_UNSOLVABLE_MS,
    MS_DEAL_1_ROWS,
    deal_from_state,
    ms_deal_order,
    ms_deal_rows,
    random_deal_order,
)


def test_microsoft_deal_1_vector() -> None:
    assert tuple(ms_deal_rows(1)) == MS_DEAL_1_ROWS


def test_microsoft_deal_is_deterministic() -> None:
    assert ms_deal_order(617) == ms_deal_order(617)
    assert ms_deal_order(1) != ms_deal_order(2)


def test_microsoft_deal_11982_is_blacklisted() -> None:
    deal = Deal.from_ms(11982)
    assert deal.is_known_unsolvable
    assert 11982 in KNOWN_UNSOLVABLE_MS


def test_microsoft_deal_bounds() -> None:
    with pytest.raises(ValueError):
        Deal.from_ms(0)
    with pytest.raises(ValueError):
        Deal.from_ms(1_000_001)


def test_random_deal_is_reproducible() -> None:
    first, seed = random_deal_order(42)
    second, seed2 = random_deal_order(42)
    assert seed == seed2 == 42
    assert first == second
    other, _ = random_deal_order(43)
    assert first != other


def test_deal_state_and_roundtrip() -> None:
    deal = Deal.from_random(123)
    state = deal.initial_state()
    assert len(state.columns) == 8
    assert sum(len(column) for column in state.columns) == 52
    rebuilt = deal_from_state(state, source="random", seed=str(123))
    assert rebuilt.order == deal.order


def test_initial_state_card_count_and_uniqueness() -> None:
    state = Deal.from_ms(1).initial_state()
    cards = [card for column in state.columns for card in column]
    assert len(cards) == 52
    assert len(set(cards)) == 52
