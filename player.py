"""Midnight Owl: a Sweepstone player.

The player is greedy: on each turn it plays the card whose capture is worth
the most points. When several cards are worth the same, it plays the one
that is worth the least itself, keeping its most valuable cards for later.
"""

import sweepstone


class Player(sweepstone.Player):
    NAME = "Midnight Owl"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def capture_gain(self, status: sweepstone.Status, card: int) -> int:
        """Returns the points that playing `card` would capture now."""
        captured = sweepstone.determine_capture(status.table, card)
        return sum(status.deck[c] for c in captured)

    def play(self, status: sweepstone.Status) -> int:
        """Plays the card with the best capture, keeping valuable cards."""

        def key(card: int) -> tuple[int, int, int]:
            # 1) the most points captured now
            # 2) on a tie, the card worth the least: valuable cards stay
            #    in hand, for a capture later
            # 3) on a further tie, the smallest card
            return (self.capture_gain(status, card), -status.deck[card], -card)

        return max(status.hand, key=key)
