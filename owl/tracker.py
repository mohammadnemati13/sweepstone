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

But the opponent's moves tell more. If it played a card that captured less
than an unseen card would have captured on the same table, it probably did
not hold that card then, and so does not hold it now. `hand_weights` gives
each unseen card a weight, `evidence` raised to the number of such moves:
1 for a card that no move speaks against, less for the others. The weights
are relative chances of being in the opponent's hand: the chance of a hand
is the product of the weights of its cards, and `expected_best_weighted`
gives the expected best reply with them.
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
    # Each move of the opponent: the table it played on, and its card
    opponent_moves: tuple[tuple[rules.Table, int], ...] = ()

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
    opponent_moves = []
    for turn, card in enumerate(history):
        side = 0 if turn % 2 == our_turn else 1
        if side == 1:
            opponent_moves.append((table, card))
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
        opponent_moves=tuple(opponent_moves),
    )


def leave_rate(knowledge: Knowledge, deck: dict[int, int]) -> float:
    """How often the opponent leaves a better capture that it could make.

    The cards the opponent played later were in its hand at each of its
    earlier moves, so its history shows, without any guess, how often it
    played a card while holding one that would have captured more. A move
    counts if the cards played later would have captured differently: with
    `n` such moves and `left` of them leaving a better capture, the rate is
    `(left + 1) / (n + 2)`, 0.5 with no evidence, near 0 for a greedy
    player such as Greedor.
    """
    moves = knowledge.opponent_moves
    checked = left = 0
    for i, (table, card) in enumerate(moves[:-1]):
        played = rules.gain(deck, table, card)
        later = [rules.gain(deck, table, c) for _, c in moves[i + 1 :]]
        # A move tells something only if some card it kept captures more,
        # or it played a capture better than all of them
        if any(g != played for g in later):
            checked += 1
            left += any(g > played for g in later)
    return (left + 1) / (checked + 2)


def hand_weights(knowledge: Knowledge, deck: dict[int, int], evidence: float | None) -> dict[int, float]:
    """The relative chance of each unseen card to be in the opponent's hand.

    A card gets a factor `evidence` for each move in which the opponent
    played a card that captured fewer points than it would have. With
    `evidence` None, the factor is the opponent's own `leave_rate`.
    """
    if evidence is None:
        evidence = leave_rate(knowledge, deck)
    weights = dict.fromkeys(knowledge.unseen, 1.0)
    if evidence == 1.0 or knowledge.opponent_hand_known:
        return weights
    for table, card in knowledge.opponent_moves:
        played = rules.gain(deck, table, card)
        for other in knowledge.unseen:
            if rules.gain(deck, table, other) > played:
                weights[other] *= evidence
    return weights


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


def expected_best_weighted(values: list[float], weights: list[float], hand_size: int) -> float:
    """Returns the expected best of a hand of `hand_size`, with weighted cards.

    The chance of a hand is the product of the weights of its cards. With
    the values sorted from the best, the best is `v[i]` when card i is in
    the hand and none of the cards before it: the weight of card i times the
    sum, over the hands of `hand_size - 1` cards after it, of their weights.
    These sums are elementary symmetric polynomials of the weights, built
    from the last card to the first. With equal weights, it is exactly
    `expected_best`.
    """
    n = len(values)
    k = min(hand_size, n)
    if k <= 0:
        return 0.0
    pairs = sorted(zip(values, weights), reverse=True)
    # sums[m]: the total weight of the hands of m cards among those after i
    sums = [1.0] + [0.0] * k
    expected = 0.0
    for value, weight in reversed(pairs):
        expected += value * weight * sums[k - 1]
        for m in range(k, 0, -1):
            sums[m] += weight * sums[m - 1]
    # sums[k] is now the total weight of all the hands
    return expected / sums[k] if sums[k] > 0 else 0.0
