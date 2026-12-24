"""Reference opponent: plays a random card (seeded, so the arena repeats)."""

import random

import sweepstone


class Player(sweepstone.Player):
    NAME = "Reference Random"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()
        self.rng = random.Random(0)

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def play(self, status: sweepstone.Status) -> int:
        return self.rng.choice(sorted(status.hand))
