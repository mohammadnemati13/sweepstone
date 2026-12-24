"""Reference opponent: never gives the opponent a good capture.

It plays the card that leaves the opponent the smallest best capture, over
all the cards the opponent may hold; on a tie, the best capture now. A
purely defensive player: it shows how much defence alone is worth.
"""

import sweepstone


class Player(sweepstone.Player):
    NAME = "Reference Cautious"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def play(self, status: sweepstone.Status) -> int:
        deck = status.deck
        unseen = set(deck) - status.hand - set(status.history)

        def points(table: set[int], card: int) -> int:
            return sum(deck[c] for c in sweepstone.determine_capture(table, card))

        def key(card: int) -> tuple[int, int, int]:
            taken = sweepstone.determine_capture(status.table, card)
            after = status.table - taken if taken else status.table | {card}
            danger = max((points(after, c) for c in unseen), default=0)
            return (-danger, points(status.table, card), -card)

        return max(status.hand, key=key)
