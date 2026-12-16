"""Midnight Owl: a Sweepstone player.

The player looks one move ahead. For every card in its hand it computes the
points the card captures now, and the points the opponent could capture on
the table that the card leaves behind. It plays the card with the best
balance between the two, keeping its most valuable cards on a tie.
"""

import sweepstone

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

    def capture_gain(self, deck: dict[int, int], table: set[int], card: int) -> int:
        """Returns the points that playing `card` on `table` would capture."""
        captured = sweepstone.determine_capture(table, card)
        return sum(deck[c] for c in captured)

    def unseen_cards(self, status: sweepstone.Status) -> set[int]:
        """Returns the cards the opponent may hold: not ours, not played."""
        return set(status.deck) - status.hand - set(status.history)

    def table_after(self, table: set[int], card: int) -> set[int]:
        """Returns the table after `card` is played on it."""
        captured = sweepstone.determine_capture(table, card)
        if captured:
            return table - captured
        return table | {card}

    def risk(self, deck: dict[int, int], table: set[int], unseen: set[int]) -> int:
        """Returns the best capture the opponent could make on `table`."""
        best = 0
        for card in unseen:
            best = max(best, self.capture_gain(deck, table, card))
        return best

    def play(self, status: sweepstone.Status) -> int:
        """Plays the card with the best balance of gain and risk."""

        unseen = self.unseen_cards(status)

        def key(card: int) -> tuple[float, int, int]:
            gain = self.capture_gain(status.deck, status.table, card)
            after = self.table_after(status.table, card)
            danger = self.risk(status.deck, after, unseen)
            # 1) our capture minus the opponent's best reply
            # 2) on a tie, the card worth the least: valuable cards stay
            # 3) on a further tie, the smallest card
            return (gain - RISK_WEIGHT * danger, -status.deck[card], -card)

        return max(status.hand, key=key)
