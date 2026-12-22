"""Checks `owl/tracker.py` against the true state of random games.

Plays random games with the official rules, and before every move compares
what the tracker deduces from the history with the hidden truth: the
opponent's hand and captures, and the discarded cards.

Run from `project-work`:

    uv run python submissions/mohammadnemati13/tools/check_tracker.py
"""

import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parents[1]))

import sweepstone  # noqa: E402

from owl import rules, tracker  # noqa: E402

GAMES = 500


def check_game(rng: random.Random) -> int:
    """Plays one random game, checking the tracker before each move."""
    num_cards = rng.randint(10, 100)
    discarded = rng.randint(0, num_cards // 2)
    deck = {c: rules.card_value(c) for c in range(1, num_cards + 1)}
    cards = list(deck)
    rng.shuffle(cards)
    each = (num_cards - discarded) // 2
    hands = [set(cards[:each]), set(cards[each : 2 * each])]
    unused = set(cards[2 * each :])
    captured: list[set[int]] = [set(), set()]
    table: set[int] = set()
    history: list[int] = []

    checks = 0
    for turn in range(2 * each):
        me, other = turn % 2, 1 - turn % 2
        status = sweepstone.Status(
            table=set(table),
            hand=set(hands[me]),
            history=list(history),
            captured=set(captured[me]),
            deck=dict(deck),
            discarded=None,
            opponent_hand=None,
            opponent_captured=None,
        )
        k = tracker.analyze(status)
        assert k.we_started == (me == 0)
        assert k.our_captured == captured[me]
        assert k.opponent_captured == captured[other]
        assert k.opponent_hand_size == len(hands[other])
        assert k.unseen == hands[other] | unused
        assert k.discarded_count == len(unused)
        assert k.our_score == sum(deck[c] for c in captured[me])
        checks += 1

        card = rng.choice(sorted(hands[me]))
        hands[me].remove(card)
        history.append(card)
        taken = sweepstone.determine_capture(table, card)
        if taken:
            table -= taken
            captured[me] |= taken
        else:
            table.add(card)
    return checks


def main() -> None:
    rng = random.Random(6)
    checks = sum(check_game(rng) for _ in range(GAMES))
    print(f"{GAMES} games, {checks} positions: the tracker matches the hidden state")


if __name__ == "__main__":
    main()
