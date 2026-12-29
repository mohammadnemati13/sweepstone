"""Midnight Owl: a Sweepstone player.

The player looks one move ahead: for every card in its hand it weighs the
points the card captures now, the points the opponent is expected to
capture in reply, over all the hands it may hold (`owl/expect.py`), and the
points we could capture on our next move, if the opponent leaves the table
alone. On a tie, it plays the smallest card.

With `USE_SAMPLING`, it plays each card against random hands of the
opponent instead (`owl/sampling.py`): our card, the opponent's reply, and
our best capture after it. On the benchmark it scores about the same, 35
times slower, so it is off.

When no card was discarded, the opponent's hand is known: then, once at
most 10 cards are left in the two hands, the player searches the rest of
the game exhaustively, with perfect information (`owl/search.py`), and
falls back on the look-ahead if the search runs out of time.

The rules are in `owl/rules.py`,
reimplemented on frozen sets and cached; what the player knows of the
hidden cards is in `owl/tracker.py`.
"""

import time

import sweepstone

from owl import expect, rules, sampling, search, state, tracker

# How much the opponent's expected best reply counts against our capture
RISK_WEIGHT = 0.5
# How much our best capture on the next move counts: the opponent plays in
# between, so it is far from certain
FUTURE_WEIGHT = 0.2
# The time for the search of a move, in seconds: the limit is 2 s, on a
# machine that may be slower than ours
SEARCH_TIME = 0.8
# How much the opponent's points count in the search (see owl/search.py)
SEARCH_ALPHA = 0.5
# Cards left in both hands at or below which the end of the game is searched
SEARCH_EXHAUSTIVE = 10
# The sampling of the opponent's hand (see owl/sampling.py): at most
# SAMPLES hands, within SAMPLE_TIME seconds; off, see above
USE_SAMPLING = False
SAMPLES = 24
SAMPLE_TIME = 0.6
SAMPLE_RISK = 0.5
SAMPLE_FUTURE = 0.4
SAMPLE_DEFENCE = 1.0


class Player(sweepstone.Player):
    NAME = "Midnight Owl"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def play(self, status: sweepstone.Status) -> int:
        """Searches the end of the game if the opponent's hand is known, else looks ahead."""
        knowledge = tracker.analyze(status)
        left = len(status.hand) + len(knowledge.unseen)
        if knowledge.opponent_hand_known and knowledge.unseen and left <= SEARCH_EXHAUSTIVE:
            start = time.perf_counter()
            searcher = search.Search(
                status.deck,
                alpha=SEARCH_ALPHA,
                exhaustive=SEARCH_EXHAUSTIVE,
                deadline=start + SEARCH_TIME,
            )
            root = state.from_hands(status.table, status.hand, set(knowledge.unseen))
            try:
                card, _ = searcher.best_move(root)
                return card
            except search.Timeout:
                pass
        if USE_SAMPLING and knowledge.unseen and len(status.hand) > 1:
            return self.sample(status, knowledge)
        return self.look_ahead(status, knowledge)

    def sample(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> int:
        """Plays the card with the best average over random hands of the opponent."""
        result = sampling.estimate(
            status.deck,
            frozenset(status.table),
            frozenset(status.hand),
            knowledge.unseen,
            knowledge.opponent_hand_size,
            risk_weight=SAMPLE_RISK,
            future_weight=SAMPLE_FUTURE,
            defence=SAMPLE_DEFENCE,
            samples=SAMPLES,
            # The same position always gives the same draws
            seed=hash(tuple(status.history)),
            deadline=time.perf_counter() + SAMPLE_TIME,
        )
        return max(result.values, key=lambda c: (result.values[c], -c))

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
            risk = expect.expected_best(replies, knowledge.opponent_hand_size)
            # Our next move: the best capture of the cards we keep
            future = max((rules.gain(deck, after, c) for c in status.hand if c != card), default=0)
            value = gain - RISK_WEIGHT * risk + FUTURE_WEIGHT * max(0, future)
            # On a tie, the smallest card
            return (value, -card)

        return max(status.hand, key=key)
