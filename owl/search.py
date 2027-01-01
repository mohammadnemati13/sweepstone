"""A max^n search over games of perfect information.

The search needs both hands. The real game hides the opponent's, so the
player searches with several hands that the opponent may hold. A `State` is
immutable and hashable, so that the search can memoize the positions it has
already seen. The memo stores the points still to come from a position, not
the points so far, so that one `Search` can be kept for a whole game: the
positions searched on one move come back on the next ones, and the work
done before a timeout is not lost.

Sweepstone is not zero-sum, so the search is not minimax: each side picks
the move that maximizes its own points minus `alpha` times the other side's
(max^n with two players). Away from the end of the game, the search stops at
`depth` plies and only the `width` most promising moves are explored at the
inner nodes. The points alone would say nothing of the table left there, so
each side also gets a share `leaf` of the best capture it could make on it.
Near the end, when few cards are left, the search goes to the end of the
game. Against a `greedy` opponent, its only move searched is its best capture.
"""

import time
from dataclasses import dataclass

from owl import rules


# The two sides: we are always side 0
US, THEM = 0, 1


@dataclass(frozen=True, slots=True)
class State:
    """A position: the table, both hands, the points so far, who moves."""

    table: rules.Table
    hands: tuple[frozenset[int], frozenset[int]]
    scores: tuple[int, int]
    to_move: int

    def is_over(self) -> bool:
        """Whether the game is over: both hands are empty."""
        return not self.hands[0] and not self.hands[1]

    def moves(self) -> frozenset[int]:
        """The cards the side to move can play."""
        return self.hands[self.to_move]

    def play(self, card: int, deck: dict[int, int]) -> "State":
        """Returns the state after the side to move plays `card`."""
        side = self.to_move
        taken = rules.capture(self.table, card)
        if taken:
            table = self.table - taken
            points = sum(deck[c] for c in taken)
        else:
            table = self.table | {card}
            points = 0
        hands = list(self.hands)
        hands[side] = hands[side] - {card}
        scores = list(self.scores)
        scores[side] += points
        return State(table, (hands[0], hands[1]), (scores[0], scores[1]), 1 - side)


def from_hands(table: set[int], ours: set[int], theirs: set[int]) -> State:
    """The state at our turn, with the points counted from now on."""
    return State(frozenset(table), (frozenset(ours), frozenset(theirs)), (0, 0), US)


class Timeout(Exception):
    """Raised inside the search when the time for the move is up."""


class Search:
    """One search, with its parameters, its deadline and its memo."""

    def __init__(
        self,
        deck: dict[int, int],
        alpha: float = 0.25,
        depth: int = 4,
        width: int = 5,
        exhaustive: int = 10,
        leaf: float = 0.0,
        deadline: float | None = None,
    ) -> None:
        self.deck = deck
        self.alpha = alpha
        self.depth = depth
        self.width = width
        # Cards left in both hands at or below which the search is exhaustive
        self.exhaustive = exhaustive
        # The share of the best next capture of each side, where the search stops
        self.leaf = leaf
        self.deadline = deadline
        # Whether the opponent always plays its best capture of the moment
        self.greedy = False
        # (table, hands, side to move, depth, width, greedy) -> points still to come
        self.memo: dict[tuple, tuple[float, float]] = {}

    def utility(self, scores: tuple[float, float], side: int) -> float:
        """What `side` maximizes: its points minus alpha times the other's."""
        return scores[side] - self.alpha * scores[1 - side]

    def ordered(self, state: State) -> list[int]:
        """The moves of `state`, the most promising first.

        A move is promising if it captures many points; a card that captures
        nothing is penalized by its value, as it gives the table more to take.
        """
        deck = self.deck

        def promise(card: int) -> tuple[int, int]:
            gain = rules.gain(deck, state.table, card)
            if not rules.capture(state.table, card):
                gain = -card // 2
            return (gain, -card)

        return sorted(state.moves(), key=promise, reverse=True)

    def value(self, state: State, depth: int) -> tuple[float, float]:
        """The points of both sides from `state` on, with best play."""
        if state.is_over():
            return state.scores
        key = (state.table, state.hands, state.to_move, depth, self.width, self.greedy)
        if (cached := self.memo.get(key)) is not None:
            return (state.scores[0] + cached[0], state.scores[1] + cached[1])
        if depth == 0:
            # What each side could capture next, if the table stayed as it is
            nexts = [max((rules.gain(self.deck, state.table, c) for c in hand), default=0) for hand in state.hands]
            credit = (self.leaf * max(0, nexts[0]), self.leaf * max(0, nexts[1]))
            self.memo[key] = credit
            return (state.scores[0] + credit[0], state.scores[1] + credit[1])
        # Checked at every position: one with many cards takes a while, and the
        # clock costs almost nothing
        if self.deadline is not None and time.perf_counter() > self.deadline:
            raise Timeout
        if self.greedy and state.to_move == THEM:
            moves = [max(state.moves(), key=lambda c: rules.greedy_key(self.deck, state.table, c))]
        else:
            moves = self.ordered(state)[: self.width]
        side = state.to_move
        best: tuple[float, float] | None = None
        for card in moves:
            result = self.value(state.play(card, self.deck), depth - 1)
            if best is None or self.utility(result, side) > self.utility(best, side):
                best = result
        self.memo[key] = (best[0] - state.scores[0], best[1] - state.scores[1])
        return best

    def best_move(self, state: State, cards: list[int] | None = None) -> tuple[int, dict[int, tuple[float, float]]]:
        """The best move of the side to move, and the value of every move.

        At the root, every move is searched, or only `cards` if given; ties go
        to the smallest card.
        """
        left = len(state.hands[0]) + len(state.hands[1])
        if left <= self.exhaustive:
            depth, saved_width = left, self.width
            # No pruning: the end of the game is searched fully. The width is part
            # of the memo's key, so it must not change from one move to the next
            self.width = self.exhaustive
        else:
            depth, saved_width = self.depth, self.width
        try:
            values = {card: self.value(state.play(card, self.deck), depth - 1) for card in sorted(cards or state.moves())}
        finally:
            self.width = saved_width
        side = state.to_move
        best = max(values, key=lambda c: (self.utility(values[c], side), -c))
        return best, values
