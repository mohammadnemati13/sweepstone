"""The state of a game of Sweepstone with perfect information.

The search of `owl/search.py` needs both hands: the real game hides the
opponent's, so the player either knows it (no card was discarded) or draws
one (later). A `State` is immutable and hashable, so that the search can
memoize the positions it has already seen.
"""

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
