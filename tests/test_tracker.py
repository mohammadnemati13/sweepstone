"""Unit tests of `owl/tracker.py`.

Run from `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
"""

import sweepstone

from owl import rules, tracker

DECK = {c: rules.card_value(c) for c in range(1, 13)}


def make_status(hand: set[int], history: list[int]) -> sweepstone.Status:
    """A status as the framework gives it in the competition: no hidden cards."""
    return sweepstone.Status(
        table=set(),  # not used by the tracker
        hand=hand,
        history=history,
        captured=set(),  # not used by the tracker
        deck=DECK,
        discarded=None,
        opponent_hand=None,
        opponent_captured=None,
    )


def test_start_of_the_game() -> None:
    k = tracker.analyze(make_status({1, 2, 3, 4, 5}, []))
    assert k.we_started
    assert k.opponent_hand_size == 5
    assert k.unseen == {6, 7, 8, 9, 10, 11, 12}
    assert k.discarded_count == 2


def test_opponent_capture_is_rebuilt() -> None:
    # The opponent plays 4, we play 6, the opponent plays 10 and takes 4 + 6
    k = tracker.analyze(make_status({1, 2, 3}, [4, 6, 10]))
    assert not k.we_started
    assert k.opponent_played == (4, 10)
    assert k.opponent_captured == {4, 6, 10}
    assert k.opponent_score == 8 + 6 + 10
    assert k.our_captured == frozenset()
    assert k.our_score == 0
    # 4 cards each: the opponent has played 2
    assert k.opponent_hand_size == 2
    assert k.unseen == {5, 7, 8, 9, 11, 12}
    assert k.discarded_count == 4
    assert not k.opponent_hand_known


def test_our_capture_is_rebuilt() -> None:
    # We play 3, the opponent plays 9, we play 12 and take 3 + 9; the
    # opponent plays 2, which stays on the table
    k = tracker.analyze(make_status({1}, [3, 9, 12, 2]))
    assert k.we_started
    assert k.our_captured == {3, 9, 12}
    assert k.our_score == -3 + 9 + 12
    assert k.opponent_captured == frozenset()
    assert k.opponent_played == (9, 2)
    assert k.opponent_hand_size == 1


def test_known_hand_without_discards() -> None:
    # 12 cards, 6 each, none discarded: the unseen cards are the opponent's
    k = tracker.analyze(make_status({1, 2, 3, 4, 5, 6}, []))
    assert k.unseen == {7, 8, 9, 10, 11, 12}
    assert k.discarded_count == 0
    assert k.opponent_hand_known
