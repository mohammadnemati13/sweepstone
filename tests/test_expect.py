"""Unit tests of `owl/expect.py`.

Run from `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
"""

import itertools
import random

import pytest

from owl import expect


def brute_force(values: list[int], hand_size: int) -> float:
    """The mean of the best value over every possible hand."""
    hands = list(itertools.combinations(values, hand_size))
    return sum(max(hand) for hand in hands) / len(hands)


def test_whole_hand_is_the_best() -> None:
    assert expect.expected_best([3, 9, -2], 3) == 9
    assert expect.expected_best([3, 9, -2], 5) == 9


def test_one_card_is_the_mean() -> None:
    assert expect.expected_best([0, 10, 20], 1) == pytest.approx(10)


def test_empty() -> None:
    assert expect.expected_best([], 3) == 0
    assert expect.expected_best([1, 2], 0) == 0


def test_two_of_three() -> None:
    # Hands {0, 10}, {0, 20}, {10, 20}: bests 10, 20, 20
    assert expect.expected_best([0, 10, 20], 2) == pytest.approx(50 / 3)


def test_same_as_brute_force() -> None:
    rng = random.Random(9)
    for _ in range(300):
        n = rng.randint(1, 8)
        k = rng.randint(1, n)
        values = [rng.randint(-20, 40) for _ in range(n)]
        assert expect.expected_best(values, k) == pytest.approx(brute_force(values, k))
