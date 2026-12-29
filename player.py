"""Midnight Owl: a Sweepstone player.

The player looks one move ahead: for every card in its hand it weighs the
points the card captures now, the points the opponent is expected to
capture in reply, over all the hands it may hold, and the points we could
capture on our next move, if the opponent leaves the table alone. On a tie,
it plays the smallest card.

When no card was discarded, the opponent's hand is known: then, once at
most 10 cards are left in the two hands, the player searches the rest of
the game exhaustively, and falls back on the look-ahead if the search runs
out of time.

The engine is in `owl/`: the rules, the card tracking and the expected
reply, and the search.

Time: the limit is 2 s per move, on a machine that may be slower than ours.
The search stops at a deadline counted from the start of the move. The
garbage collector is turned off: now and then it ran a full collection over
the million cached captures, which stopped a move for up to 0.35 s. The
player makes almost no reference cycles, so reference counting alone frees
its memory.
"""

import gc
import time

import sweepstone

from owl import rules, search, tracker

# How much the opponent's expected best reply counts against our capture
RISK_WEIGHT = 0.5
# How much our best capture on the next move counts: the opponent plays in
# between, so it is far from certain
FUTURE_WEIGHT = 0.2
# The time for the search of a move, in seconds, from the start of the move
SEARCH_TIME = 0.8
# How much the opponent's points count in the search
SEARCH_ALPHA = 0.5
# Cards left in both hands at or below which the end of the game is searched
SEARCH_EXHAUSTIVE = 10


class Player(sweepstone.Player):
    NAME = "Midnight Owl"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()

    def game_start(self, status: sweepstone.Status) -> None:
        """Turns off the garbage collector, which paused some moves."""
        gc.disable()

    def play(self, status: sweepstone.Status) -> int:
        """Searches the end of the game if the opponent's hand is known, else looks ahead."""
        deadline = time.perf_counter() + SEARCH_TIME
        knowledge = tracker.analyze(status)
        left = len(status.hand) + len(knowledge.unseen)
        if knowledge.opponent_hand_known and knowledge.unseen and left <= SEARCH_EXHAUSTIVE:
            searcher = search.Search(
                status.deck,
                alpha=SEARCH_ALPHA,
                exhaustive=SEARCH_EXHAUSTIVE,
                deadline=deadline,
            )
            root = search.from_hands(status.table, status.hand, set(knowledge.unseen))
            try:
                card, _ = searcher.best_move(root)
                return card
            except search.Timeout:
                pass
        return self.look_ahead(status, knowledge)

    def look_ahead(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> int:
        """Plays the card with the best balance of gain, risk and future."""
        deck = status.deck
        table = frozenset(status.table)
        unseen = list(knowledge.unseen)

        def key(card: int) -> tuple[float, int]:
            gain = rules.gain(deck, table, card)
            after = rules.table_after(table, card)
            # The opponent's reply: its best card, on average over its hands
            replies = [rules.gain(deck, after, c) for c in unseen]
            risk = tracker.expected_best(replies, knowledge.opponent_hand_size)
            # Our next move: the best capture of the cards we keep
            future = max((rules.gain(deck, after, c) for c in status.hand if c != card), default=0)
            value = gain - RISK_WEIGHT * risk + FUTURE_WEIGHT * max(0, future)
            # On a tie, the smallest card
            return (value, -card)

        return max(status.hand, key=key)
