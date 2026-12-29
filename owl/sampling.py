"""Determinization: sampling the opponent's hidden hand.

The opponent holds `hand_size` of the unseen cards. A *determinization* is
one such hand, drawn at random: with it, the next moves have perfect
information, and each of our cards can be played out against it. Over many
draws, the average value of a card estimates its value in the real game,
with the hand hidden.

For each draw and each of our cards, three moves are played:

1. our card, which captures `gain` points;
2. the opponent's reply in that hand, worth `reply` points to it;
3. our best capture on the table left after the reply, `next`.

The value of the card for that draw is

    gain - risk_weight * reply + future_weight * max(0, next)

The opponent is modelled as a player like us: its reply is the card that
maximizes its capture minus `defence` times the best capture it leaves us
(the smallest card on a tie). With `defence = 0` it is greedy, like Greedor.
"""

import random
import time
from dataclasses import dataclass

from owl import rules


@dataclass
class Estimate:
    """The average value of each card, over `samples` draws."""

    values: dict[int, float]
    samples: int


def best_capture(deck: dict[int, int], table: rules.Table, cards: list[int]) -> int:
    """The points of the best capture of `cards` on `table`, 0 if none."""
    return max((rules.gain(deck, table, c) for c in cards), default=0)


def reply(deck: dict[int, int], table: rules.Table, hand: list[int], ours: list[int], defence: float) -> int:
    """The opponent's reply: its capture minus what it leaves us next."""

    def key(card: int) -> tuple[float, int]:
        gain = rules.gain(deck, table, card)
        threat = best_capture(deck, rules.table_after(table, card), ours) if defence else 0
        return (gain - defence * max(0, threat), -card)

    return max(hand, key=key)


def estimate(
    deck: dict[int, int],
    table: rules.Table,
    hand: frozenset[int],
    unseen: frozenset[int],
    hand_size: int,
    risk_weight: float,
    future_weight: float,
    defence: float,
    samples: int,
    seed: int,
    deadline: float | None = None,
) -> Estimate:
    """Plays each card of `hand` against up to `samples` random hands of the opponent.

    The draws depend only on `seed`, so that the same position gives the
    same draws. If `deadline` comes first, the estimate stops early, with at
    least one draw done.
    """
    rng = random.Random(seed)
    pool = sorted(unseen)
    cards = sorted(hand)
    totals = dict.fromkeys(cards, 0.0)
    size = min(hand_size, len(pool))
    done = 0
    for _ in range(samples):
        if done and deadline is not None and time.perf_counter() > deadline:
            break
        opponent = rng.sample(pool, size)
        for card in cards:
            rest = [c for c in cards if c != card]
            gain = rules.gain(deck, table, card)
            after = rules.table_after(table, card)
            if opponent:
                answer = reply(deck, after, opponent, rest, defence)
                reply_gain = rules.gain(deck, after, answer)
                after = rules.table_after(after, answer)
            else:
                reply_gain = 0
            nxt = best_capture(deck, after, rest)
            totals[card] += gain - risk_weight * reply_gain + future_weight * max(0, nxt)
        done += 1
    return Estimate({c: totals[c] / done for c in cards}, done)
