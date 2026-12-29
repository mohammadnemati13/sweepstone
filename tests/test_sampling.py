"""Unit tests of `owl/sampling.py`.

Run from `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
"""

from owl import rules, sampling

DECK = {c: rules.card_value(c) for c in range(1, 21)}


def test_greedy_reply_takes_the_best_capture() -> None:
    # On {4, 12}: 16 takes 4 + 12, 13 takes nothing
    table = frozenset({4, 12})
    assert sampling.reply(DECK, table, [13, 16], [], defence=0.0) == 16


def test_defensive_reply_avoids_a_setup() -> None:
    # On {1}: 3 and 6 capture nothing, but leaving {1, 3} lets our 4 take
    # 1 + 3 + 4 = 6 points; leaving {1, 6} gives our 4 nothing
    table = frozenset({1})
    assert sampling.reply(DECK, table, [3, 6], [4], defence=0.0) == 3
    assert sampling.reply(DECK, table, [3, 6], [4], defence=1.0) == 6


def test_known_hand_is_exact() -> None:
    # The opponent holds all the unseen cards: every draw is the same
    table = frozenset({4, 12})
    result = sampling.estimate(
        DECK, table, frozenset({16, 1}), frozenset({5, 2}), 2,
        risk_weight=1.0, future_weight=0.0, defence=0.0, samples=5, seed=0,
    )
    assert result.samples == 5
    # 16 takes 4 + 12 + 16 = 52; the table is empty, the reply takes nothing
    assert result.values[16] == 52
    # 1 stays, and the opponent's 5 takes 1 + 4
    assert result.values[1] == -rules.gain(DECK, frozenset({1, 4, 12}), 5)


def test_same_seed_same_estimate() -> None:
    args = (DECK, frozenset({3, 7}), frozenset({10, 11, 14}), frozenset({1, 2, 5, 6, 8, 9, 12}), 3)
    kwargs = dict(risk_weight=0.5, future_weight=0.4, defence=1.0, samples=20)
    a = sampling.estimate(*args, **kwargs, seed=42)
    b = sampling.estimate(*args, **kwargs, seed=42)
    assert a == b
    assert set(a.values) == {10, 11, 14}
