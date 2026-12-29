"""A depth-limited max^n search over games of perfect information.

Sweepstone is not zero-sum, so the search is not minimax: each side picks
the move that maximizes its own points minus `alpha` times the other side's
(max^n with two players). The ranking counts our own points, so `alpha` is
small: the opponent's points matter only a little.

Away from the end of the game, the search stops at `depth` plies and only
the `width` most promising moves are explored at the inner nodes (all of
them at the root). Near the end, when few cards are left, the search goes to
the end of the game. Positions are memoized within a search.
"""

import time

from owl import rules
from owl.state import State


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
        deadline: float | None = None,
    ) -> None:
        self.deck = deck
        self.alpha = alpha
        self.depth = depth
        self.width = width
        # Cards left in both hands at or below which the search is exhaustive
        self.exhaustive = exhaustive
        self.deadline = deadline
        self.memo: dict[tuple[State, int], tuple[float, float]] = {}
        self.nodes = 0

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
        if state.is_over() or depth == 0:
            return state.scores
        key = (state, depth)
        if (cached := self.memo.get(key)) is not None:
            return cached
        self.nodes += 1
        if self.deadline is not None and self.nodes % 256 == 0 and time.perf_counter() > self.deadline:
            raise Timeout
        moves = self.ordered(state)
        if len(moves) > self.width:
            moves = moves[: self.width]
        side = state.to_move
        best: tuple[float, float] | None = None
        for card in moves:
            result = self.value(state.play(card, self.deck), depth - 1)
            if best is None or self.utility(result, side) > self.utility(best, side):
                best = result
        self.memo[key] = best
        return best

    def best_move(self, state: State) -> tuple[int, dict[int, tuple[float, float]]]:
        """The best move of the side to move, and the value of every move.

        At the root, every move is searched; ties go to the smallest card.
        """
        left = len(state.hands[0]) + len(state.hands[1])
        if left <= self.exhaustive:
            depth, saved_width = left, self.width
            self.width = left  # no pruning: the end of the game is searched fully
        else:
            depth, saved_width = self.depth, self.width
        try:
            values = {card: self.value(state.play(card, self.deck), depth - 1) for card in sorted(state.moves())}
        finally:
            self.width = saved_width
        side = state.to_move
        best = max(values, key=lambda c: (self.utility(values[c], side), -c))
        return best, values
