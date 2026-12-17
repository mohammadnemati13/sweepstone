"""Midnight Owl: a Sweepstone player.

The player looks one move ahead. For every card in its hand it computes the
points the card captures now, and the points the opponent could capture on
the table that the card leaves behind. It plays the card with the best
balance between the two, keeping its most valuable cards on a tie.

The rules are in `owl/rules.py`, reimplemented on frozen sets and cached.
"""

import sweepstone

from owl import rules

# How much the opponent's best reply counts against our own capture
RISK_WEIGHT = 0.5


class Player(sweepstone.Player):
    NAME = "Midnight Owl"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def unseen_cards(self, status: sweepstone.Status) -> set[int]:
        """Returns the cards the opponent may hold: not ours, not played."""
        return set(status.deck) - status.hand - set(status.history)

    def risk(self, deck: dict[int, int], table: rules.Table, unseen: set[int]) -> int:
        """Returns the best capture the opponent could make on `table`."""
        return max((rules.gain(deck, table, card) for card in unseen), default=0)

    def play(self, status: sweepstone.Status) -> int:
        """Plays the card with the best balance of gain and risk."""

        deck = status.deck
        table = frozenset(status.table)
        unseen = self.unseen_cards(status)

        def key(card: int) -> tuple[float, int, int]:
            gain = rules.gain(deck, table, card)
            danger = self.risk(deck, rules.table_after(table, card), unseen)
            # 1) our capture minus the opponent's best reply
            # 2) on a tie, the card worth the least: valuable cards stay
            # 3) on a further tie, the smallest card
            return (gain - RISK_WEIGHT * danger, -deck[card], -card)

        return max(status.hand, key=key)
