"""What the player knows of the hidden cards.

`sweepstone.Status` gives the table, our hand, and the list of all the cards
played, in order. The opponent's hand is hidden, but its size and the cards
it may hold are not: they are neither in our hand nor played yet. What is
left unknown is only which of these unseen cards were discarded.

With no other information, every set of `opponent_hand_size` unseen cards is
equally likely to be the opponent's hand. But a card that the opponent left
on the table may be a trap, set for another card of its hand: the unseen
cards that capture it now get a higher weight. The chance of a hand is the
product of the weights of its cards, and `expected_best` gives the expected
value of its best card exactly.

The history also shows whether the opponent is greedy, like Greedor the
Collector: see `greedy_unseen`.
"""

from dataclasses import dataclass
from math import inf

import sweepstone

from owl import rules


@dataclass(frozen=True)
class Knowledge:
    """What the player can deduce of the opponent's hand from a `Status`."""

    # The number of cards still in the opponent's hand
    opponent_hand_size: int
    # The cards that are neither ours nor played: the opponent's hand, and
    # the discarded cards
    unseen: frozenset[int]
    # How likely each unseen card is in the opponent's hand, relative to the
    # others
    weights: dict[int, float]
    # Whether the opponent seems to play its best capture at every move
    opponent_greedy: bool = False

    @property
    def opponent_hand_known(self) -> bool:
        """Whether the opponent's hand is exactly the unseen cards."""
        return len(self.unseen) == self.opponent_hand_size


def analyze(status: sweepstone.Status, trap_weight: float = 1.0, greedy_moves: float = inf) -> Knowledge:
    """Counts the opponent's cards, and lists those it may hold.

    The players alternate, both start with the same number of cards, and we
    are about to move. If the number of cards played is even, both have
    played the same number; if it is odd, the opponent moved first and has
    played one more.

    After `greedy_moves` moves of a greedy opponent, the cards it would have
    played already are left out, and there are no traps.
    """
    size = len(status.hand) - len(status.history) % 2
    unseen = frozenset(status.deck) - status.hand - set(status.history)
    if len(status.history[::-2]) >= greedy_moves:
        possible = greedy_unseen(status, unseen)
        # Too few cards for its hand: it is not greedy after all
        if possible is not None and len(possible) >= size:
            return Knowledge(size, possible, dict.fromkeys(possible, 1.0), opponent_greedy=True)
    return Knowledge(
        opponent_hand_size=size,
        unseen=unseen,
        weights=trap_weights(status, unseen, trap_weight),
    )


def trap_weights(status: sweepstone.Status, unseen: frozenset[int], trap_weight: float) -> dict[int, float]:
    """The weight of each unseen card: `trap_weight` if it springs a trap, else 1.

    A card springs a trap if it captures, for some points, a card that the
    opponent left on the table.
    """
    # The last card played is the opponent's, and so is every other one
    # before it. Those still on the table captured nothing when played
    left = status.table & set(status.history[::-2])
    table = frozenset(status.table)

    def is_trap(card: int) -> bool:
        return bool(rules.capture(table, card) & left) and rules.gain(status.deck, table, card) > 0

    return {card: trap_weight if left and is_trap(card) else 1.0 for card in unseen}


def greedy_unseen(status: sweepstone.Status, unseen: frozenset[int]) -> frozenset[int] | None:
    """The unseen cards that a greedy opponent may hold; None if it is not greedy.

    The opponent held each card it played, and each card it still holds, at
    all of its moves before. A greedy player never leaves a better card in its
    hand: if it did, it is not greedy.
    """
    deck = status.deck
    table: rules.Table = frozenset()
    # Each move of the opponent: the table before it, and the key of its card
    moves: list[tuple[rules.Table, tuple[int, int]]] = []

    def was_left(card: int) -> bool:
        return all(rules.greedy_key(deck, before, card) < key for before, key in moves)

    for turn, card in enumerate(status.history):
        # The last card played is the opponent's, and so is every other one
        if (len(status.history) - turn) % 2:
            if not was_left(card):
                return None
            moves.append((table, rules.greedy_key(deck, table, card)))
        table = rules.table_after(table, card)
    return frozenset(c for c in unseen if was_left(c))


def expected_best(values: list[float], weights: list[float], hand_size: int) -> float:
    """Returns the expected best of `hand_size` values drawn from `values`.

    The chance of a hand is the product of the weights of its cards. With the
    values sorted from the best, the best is value i when card i is in the hand
    and no card before it is: its weight, times the total weight of the sets
    of `hand_size - 1` cards after it. These totals are built from the last
    card to the first. With `hand_size` at least `len(values)`, it is the best
    value; with no values, or an empty hand, 0.
    """
    k = min(hand_size, len(values))
    if k <= 0:
        return 0.0
    if k == len(values):
        return float(max(values))
    # totals[m]: the total weight of the sets of m cards among those seen so far
    totals = [1.0] + [0.0] * k
    expected = 0.0
    for value, weight in sorted(zip(values, weights)):
        expected += value * weight * totals[k - 1]
        for m in range(k, 0, -1):
            totals[m] += weight * totals[m - 1]
    return expected / totals[k]
