"""Unit tests of `owl/rules.py`.

Run from `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
"""

import random

import pytest
import sweepstone

from owl import rules

# The values of the first 15 cards, from docs/rules.md
FIRST_VALUES = [1, -4, -3, 8, -5, 6, -7, 16, 9, 10, -11, 12, -13, 14, 15]


# --- card values -------------------------------------------------------------


def test_first_card_values() -> None:
    assert [rules.card_value(c) for c in range(1, 16)] == FIRST_VALUES


@pytest.mark.parametrize("card, value", [(32, 64), (64, 128), (97, -97), (100, 100), (91, 91)])
def test_card_values_beyond_the_table(card: int, value: int) -> None:
    # 32 and 64 are powers of two, 97 is prime, 91 = 7 * 13 is not
    assert rules.card_value(card) == value


@pytest.mark.parametrize("n, prime", [(0, False), (1, False), (2, True), (9, False), (49, False), (89, True)])
def test_is_prime(n: int, prime: bool) -> None:
    assert rules.is_prime(n) is prime


# --- captures: the example of docs/rules.md ----------------------------------


def test_example_of_the_rules() -> None:
    # {1, 9} and {2, 8} both use 2 cards: {1, 9} has the smallest card
    table = frozenset({1, 2, 3, 4, 5, 8, 9})
    assert rules.capture(table, 10) == {1, 9, 10}


def test_fewest_cards_win() -> None:
    # 6 = 1 + 5 = 1 + 2 + 3: two cards beat three
    assert rules.capture(frozenset({1, 2, 3, 5}), 6) == {1, 5, 6}
    # 7 = 2 + 5 = 1 + 2 + 4: two cards beat three, even without the 1
    assert rules.capture(frozenset({1, 2, 4, 5}), 7) == {2, 5, 7}


def test_no_capture() -> None:
    assert rules.capture(frozenset(), 5) == frozenset()
    assert rules.capture(frozenset({4, 6}), 5) == frozenset()
    assert rules.capture(frozenset({10, 20}), 5) == frozenset()


def test_capture_of_a_single_equal_card() -> None:
    assert rules.capture(frozenset({3, 7}), 7) == {7}


def test_capture_of_the_whole_table() -> None:
    assert rules.capture(frozenset({1, 2, 3, 4}), 10) == {1, 2, 3, 4, 10}


# --- table_after and gain ----------------------------------------------------


def test_table_after_a_capture() -> None:
    assert rules.table_after(frozenset({1, 2, 3, 4, 5, 8, 9}), 10) == {2, 3, 4, 5, 8}


def test_table_after_no_capture() -> None:
    assert rules.table_after(frozenset({4, 6}), 5) == {4, 5, 6}


def test_gain() -> None:
    deck = {c: rules.card_value(c) for c in range(1, 11)}
    # {1, 9, 10}: 1 + 9 + 10
    assert rules.gain(deck, frozenset({1, 2, 3, 4, 5, 8, 9}), 10) == 20
    assert rules.gain(deck, frozenset({4, 6}), 5) == 0


# --- against the framework ---------------------------------------------------


def test_same_as_determine_capture() -> None:
    rng = random.Random(2026)
    for _ in range(5_000):
        size = rng.randint(1, 100)
        table = set(rng.sample(range(1, size + 1), rng.randint(0, min(size, 25))))
        card = rng.randint(1, 100)
        table.discard(card)
        expected = sweepstone.determine_capture(table, card)
        assert set(rules.capture(frozenset(table), card)) == expected, (sorted(table), card)


def test_cache_returns_the_same_result() -> None:
    table = frozenset({1, 2, 3, 4, 5, 8, 9})
    first = rules.capture(table, 10)
    assert rules.capture(table, 10) is first
