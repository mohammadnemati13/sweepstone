"""Midnight Owl: a Sweepstone player.

The player looks one move ahead. For every card in its hand it weighs three
things on the table that the card leaves behind:

- the points the card captures now;
- the points the opponent is expected to capture in reply, over all the
  hands it may hold (`owl/expect.py`);
- the points we could capture on our next move, if the opponent leaves the
  table alone.

On a tie, it plays the smallest card. The rules are in `owl/rules.py`,
reimplemented on frozen sets and cached; what the player knows of the
hidden cards is in `owl/tracker.py`.
"""

import sweepstone

from owl import expect, rules, tracker

# How much the opponent's expected best reply counts against our capture
RISK_WEIGHT = 0.5
# How much our best capture on the next move counts: the opponent plays in
# between, so it is far from certain
FUTURE_WEIGHT = 0.2


class Player(sweepstone.Player):
    NAME = "Midnight Owl"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def play(self, status: sweepstone.Status) -> int:
        """Plays the card with the best balance of gain, risk and future."""

        deck = status.deck
        table = frozenset(status.table)
        knowledge = tracker.analyze(status)
        unseen = list(knowledge.unseen)

        def key(card: int) -> tuple[float, int]:
            gain = rules.gain(deck, table, card)
            after = rules.table_after(table, card)
            # The opponent's reply: its best card, on average over its hands
            replies = [rules.gain(deck, after, c) for c in unseen]
            risk = expect.expected_best(replies, knowledge.opponent_hand_size)
            # Our next move: the best capture of the cards we keep
            future = max((rules.gain(deck, after, c) for c in status.hand if c != card), default=0)
            value = gain - RISK_WEIGHT * risk + FUTURE_WEIGHT * max(0, future)
            # On a tie, the smallest card
            return (value, -card)

        return max(status.hand, key=key)
