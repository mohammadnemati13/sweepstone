"""What the player knows of the hidden cards.

`sweepstone.Status` gives the table, our hand, our captures, and the list of
all the cards played, in order. The opponent's hand and captures are hidden,
but they can be rebuilt: replaying `history` from an empty table, with the
same rules, gives every capture of both players. What is left unknown is
only which of the unseen cards the opponent holds, and which were discarded.

With no other information, every set of `opponent_hand_size` unseen cards is
equally likely to be the opponent's hand. `expected_best` gives the expected
value of its best card exactly: with the values sorted from the best,
`v[0] >= v[1] >= ...`, the best card of a hand of `k` among `n` cards is
`v[i]` with probability `C(n - 1 - i, k - 1) / C(n, k)`.
"""

from dataclasses import dataclass
from math import comb

import sweepstone

from owl import rules


@dataclass(frozen=True)
class Knowledge:
    """Everything the player can deduce from a `sweepstone.Status`."""

    # Whether we moved first in this game
    we_started: bool
    # The cards captured by each side, rebuilt from the history
    our_captured: frozenset[int]
    opponent_captured: frozenset[int]
    # The points of each side so far
    our_score: int
    opponent_score: int
    # The cards the opponent has played
    opponent_played: tuple[int, ...]
    # The number of cards still in the opponent's hand
    opponent_hand_size: int
    # The cards that are neither ours nor played: the opponent's hand, and
    # the discarded cards
    unseen: frozenset[int]
    # The number of discarded cards among `unseen`
    discarded_count: int

    @property
    def opponent_hand_known(self) -> bool:
        """Whether the opponent's hand is exactly the unseen cards."""
        return self.discarded_count == 0


def analyze(status: sweepstone.Status) -> Knowledge:
    """Rebuilds the game from `status.history`.

    The players alternate, and both start with the same number of cards. We
    are about to move, so if the number of cards played is even we moved
    first, and if it is odd the opponent did.
    """
    history = status.history
    we_started = len(history) % 2 == 0
    our_turn = 0 if we_started else 1

    table: rules.Table = frozenset()
    captured: list[set[int]] = [set(), set()]  # [ours, opponent's]
    for turn, card in enumerate(history):
        side = 0 if turn % 2 == our_turn else 1
        taken = rules.capture(table, card)
        if taken:
            captured[side] |= taken
            table = table - taken
        else:
            table = table | {card}

    opponent_played = tuple(card for turn, card in enumerate(history) if turn % 2 != our_turn)
    our_played = len(history) - len(opponent_played)
    # Both players start with the same number of cards
    cards_each = len(status.hand) + our_played
    opponent_hand_size = cards_each - len(opponent_played)
    unseen = frozenset(status.deck) - status.hand - set(history)

    deck = status.deck
    return Knowledge(
        we_started=we_started,
        our_captured=frozenset(captured[0]),
        opponent_captured=frozenset(captured[1]),
        our_score=sum(deck[c] for c in captured[0]),
        opponent_score=sum(deck[c] for c in captured[1]),
        opponent_played=opponent_played,
        opponent_hand_size=opponent_hand_size,
        unseen=unseen,
        discarded_count=len(unseen) - opponent_hand_size,
    )


def expected_best(values: list[float], hand_size: int) -> float:
    """Returns the expected best of `hand_size` values drawn from `values`.

    The draw is uniform, without replacement. With `hand_size` at least
    `len(values)`, it is the best value; with no values, or an empty hand, 0.
    """
    n = len(values)
    k = min(hand_size, n)
    if k <= 0:
        return 0.0
    ordered = sorted(values, reverse=True)
    if k == n:
        return float(ordered[0])
    total = comb(n, k)
    expected = 0.0
    # The best card cannot be one of the last k - 1: some card above it is in the hand
    for i in range(n - k + 1):
        expected += ordered[i] * comb(n - 1 - i, k - 1)
    return expected / total
