"""Unit tests of `owl/state.py` and `owl/search.py`.

Run from `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
"""

import random

from owl import rules, search, state

DECK = {c: rules.card_value(c) for c in range(1, 21)}


def test_play_a_capture() -> None:
    s = state.from_hands({1, 9}, {10, 3}, {4, 5})
    after = s.play(10, DECK)
    assert after.table == frozenset()
    assert after.hands == (frozenset({3}), frozenset({4, 5}))
    assert after.scores == (1 + 9 + 10, 0)
    assert after.to_move == state.THEM


def test_play_without_capture() -> None:
    s = state.from_hands({4}, {3}, {7})
    after = s.play(3, DECK)
    assert after.table == {3, 4}
    assert after.scores == (0, 0)
    # The opponent's 7 then takes 3 + 4: 7 is prime, 3 is prime, 4 is 8 points
    last = after.play(7, DECK)
    assert last.scores == (0, -7 - 3 + 8)
    assert last.is_over()


def test_takes_the_obvious_capture() -> None:
    # 16 takes 4 + 12 now: 32 + 8 + 12 points. Playing 1 first would let
    # the opponent's 5 take 1 + 4, and then 16 would capture nothing
    s = state.from_hands({4, 12}, {16, 1}, {5, 2})
    card, _ = search.Search(DECK).best_move(s)
    assert card == 16


def brute_force(s: state.State, alpha: float) -> tuple[float, float]:
    """max^n to the end of the game, without pruning or memo."""
    if s.is_over():
        return s.scores
    side = s.to_move
    results = [brute_force(s.play(c, DECK), alpha) for c in sorted(s.moves())]
    return max(results, key=lambda r: r[side] - alpha * r[1 - side])


def test_exhaustive_search_is_exact() -> None:
    rng = random.Random(10)
    for _ in range(40):
        cards = rng.sample(range(1, 21), 8)
        table = set(cards[:2])
        s = state.from_hands(table, set(cards[2:5]), set(cards[5:8]))
        searcher = search.Search(DECK, alpha=0.5, exhaustive=10)
        card, values = searcher.best_move(s)
        expected = brute_force(s, 0.5)
        assert values[card] == expected
