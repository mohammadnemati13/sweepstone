"""Card tracking: what the player knows about the game from its history.

`sweepstone.Status` gives the table, our hand, our captures, and the list of
all the cards played, in order. The opponent's hand and captures are hidden,
but they can be rebuilt: replaying `history` from an empty table, with the
same rules, gives every capture of both players. What is left unknown is
only which of the unseen cards the opponent holds, and which were discarded.
"""

from dataclasses import dataclass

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
