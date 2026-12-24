"""Reference opponent: the best capture now; on a tie, the smallest card.

The same strategy as Greedor the Collector, so that the arena can measure it
without the course's submissions.
"""

import sweepstone


class Player(sweepstone.Player):
    NAME = "Reference Greedy"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def play(self, status: sweepstone.Status) -> int:
        def key(card: int) -> tuple[int, int]:
            taken = sweepstone.determine_capture(status.table, card)
            return (sum(status.deck[c] for c in taken), -card)

        return max(status.hand, key=key)
