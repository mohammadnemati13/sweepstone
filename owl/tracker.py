"""What the player knows of the hidden cards.

`sweepstone.Status` gives the table, our hand, and the list of all the cards
played, in order. The opponent's hand is hidden, but its size and the cards
it may hold are not: they are neither in our hand nor played yet. What is
left unknown is only which of these unseen cards were discarded.

With no other information, every set of `opponent_hand_size` unseen cards is
equally likely to be the opponent's hand. `expected_best` gives the expected
value of its best card exactly: with the values sorted from the best,
`v[0] >= v[1] >= ...`, the best card of a hand of `k` among `n` cards is
`v[i]` with probability `C(n - 1 - i, k - 1) / C(n, k)`.
"""

from dataclasses import dataclass
from math import comb

import sweepstone


@dataclass(frozen=True)
class Knowledge:
    """What the player can deduce of the opponent's hand from a `Status`."""

    # The number of cards still in the opponent's hand
    opponent_hand_size: int
    # The cards that are neither ours nor played: the opponent's hand, and
    # the discarded cards
    unseen: frozenset[int]

    @property
    def opponent_hand_known(self) -> bool:
        """Whether the opponent's hand is exactly the unseen cards."""
        return len(self.unseen) == self.opponent_hand_size


def analyze(status: sweepstone.Status) -> Knowledge:
    """Counts the opponent's cards, and lists those it may hold.

    The players alternate, both start with the same number of cards, and we
    are about to move. If the number of cards played is even, both have
    played the same number; if it is odd, the opponent moved first and has
    played one more.
    """
    return Knowledge(
        opponent_hand_size=len(status.hand) - len(status.history) % 2,
        unseen=frozenset(status.deck) - status.hand - set(status.history),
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
