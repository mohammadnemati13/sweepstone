"""Midnight Owl: a Sweepstone player.

For now the player is only a skeleton: it plays the smallest card in its
hand. The strategy is added step by step.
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

    def play(self, status: sweepstone.Status) -> int:
        """Plays the smallest card in the hand."""
        return min(status.hand)
