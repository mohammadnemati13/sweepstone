"""Midnight Owl: a Sweepstone player.

The player first looks one move ahead: for every card in its hand it weighs
the points the card captures now, the points the opponent is expected to
capture in reply, over all the hands it may hold, and the points we could
capture on our next move, if the opponent leaves the table alone. On a tie,
it prefers the smallest card.

The 5 best cards are then searched 3 moves deep (ours, the opponent's, ours)
against 10 hands that the opponent may hold. Where the search stops, each
side is credited with a share of its best next capture: without the credit
for our own, most of the gain of the search was lost. The card with the best
average, plus half of its look-ahead value, is played.

Near the end, once at most 10 cards are left in the two hands, the player
searches the rest of the game exhaustively. When no card was discarded, the
opponent's hand is known, and there is one search; otherwise, if the unseen
cards allow at most 10 hands for the opponent, the player searches each of
them and plays the card that is best on average, and if they allow more, it
searches a sample of 10 of them. Against the Oracle of Phantom Hands, most
of the points we lost were lost in the last quarter of the game, with many
unseen cards: the sample won them back. One search memo is kept for the
whole game. If the search runs out of time, the player uses the hands it has
finished, or the look-ahead if there is none.

The weights below were tuned on some deals and checked on others, against
several opponents. The engine is in `owl/`: the rules, the card tracking and
the expected reply, and the search.

Time: the limit is 2 s per move, on a machine that may be slower than ours.
The search stops at a deadline counted from the start of the move. The
garbage collector is turned off: now and then it ran a full collection over
the million cached captures, which stopped a move for up to 0.35 s. The
player makes almost no reference cycles, so reference counting alone frees
its memory.

Safety: two forfeits remove a player from the competition, and any exception
is a forfeit. `play` catches whatever goes wrong in the engine and plays the
best capture instead, or, if that fails too, the smallest card.
"""

import gc
import random
import time
import traceback
from collections.abc import Iterable
from contextlib import suppress
from itertools import combinations
from math import comb

import sweepstone

from owl import rules, search, tracker

# How much the opponent's expected best reply counts against our capture
RISK_WEIGHT = 0.5
# How much our best capture on the next move counts: the opponent plays in
# between, so it is far from certain. With 0 the player loses 30% of its
# points or more; from 0.2 to 0.5 it changes little
FUTURE_WEIGHT = 0.3
# The time for the search of a move, in seconds, from the start of the move
SEARCH_TIME = 0.8
# How much the opponent's points count in the search
SEARCH_ALPHA = 0.5
# Cards left in both hands at or below which the end of the game is searched
SEARCH_EXHAUSTIVE = 10
# The most hands the opponent may hold for which the end is searched (with
# no card discarded, there is only one)
SEARCH_HANDS = 10
# In the middle of the game: the moves searched, the first one included, the
# cards of ours searched (the best of the look-ahead), and the hands sampled
MIDDLE_DEPTH = 3
MIDDLE_CARDS = 5
MIDDLE_SAMPLES = 10
# How much the look-ahead value of a card adds to its search value
LOOK_AHEAD_WEIGHT = 0.5
# The hands sampled when the opponent may hold more than SEARCH_HANDS
SEARCH_SAMPLES = 10


class Player(sweepstone.Player):
    NAME = "Midnight Owl"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()
        self.searcher: search.Search | None = None

    def new_search(self, status: sweepstone.Status) -> search.Search:
        return search.Search(
            status.deck, alpha=SEARCH_ALPHA, depth=MIDDLE_DEPTH, exhaustive=SEARCH_EXHAUSTIVE, leaf=FUTURE_WEIGHT
        )

    def game_start(self, status: sweepstone.Status) -> None:
        """Starts a new search memo, and turns off the garbage collector."""
        gc.disable()
        self.searcher = self.new_search(status)

    def play(self, status: sweepstone.Status) -> int:
        """Returns the card of the engine; if it fails, still a legal card."""
        try:
            card = self.choose(status)
            if card in status.hand:
                return card
        except Exception:  # noqa: BLE001 - any exception would forfeit the game
            # The memo may be broken, or have filled the memory: drop it
            self.searcher = None
            with suppress(Exception):
                # Shown by the framework with -vv, and by the arena
                traceback.print_exc()
        return self.emergency(status)

    def emergency(self, status: sweepstone.Status) -> int:
        """The best capture now, without the engine; if it fails, the smallest card."""

        def gain(card: int) -> int:
            return sum(status.deck[c] for c in sweepstone.determine_capture(status.table, card))

        try:
            return max(status.hand, key=lambda c: (gain(c), -c))
        except Exception:  # noqa: BLE001
            return min(status.hand)

    def choose(self, status: sweepstone.Status) -> int:
        """Searches the game to its end if few cards are left, else 3 moves deep."""
        deadline = time.perf_counter() + SEARCH_TIME
        knowledge = tracker.analyze(status)
        if knowledge.opponent_hand_size and len(status.hand) > 1:
            if self.searcher is None:
                self.searcher = self.new_search(status)
            # The same search for the whole game: its memo already holds the
            # positions searched on our last moves
            self.searcher.deadline = deadline
            try:
                if len(status.hand) + knowledge.opponent_hand_size <= SEARCH_EXHAUSTIVE:
                    return self.endgame(status, knowledge)
                return self.middle(status, knowledge)
            except search.Timeout:
                pass
        return self.look_ahead(status, knowledge)

    def middle(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> int:
        """Searches our best cards a few moves deep, on a sample of hands."""
        balance = self.balance(status, knowledge)
        cards = sorted(balance, key=lambda c: (-balance[c], c))[:MIDDLE_CARDS]
        samples = 1 if knowledge.opponent_hand_known else MIDDLE_SAMPLES
        values = self.search_hands(status, sample_hands(status, knowledge, samples), cards)
        return max(cards, key=lambda c: (values[c] + LOOK_AHEAD_WEIGHT * balance[c], -c))

    def endgame(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> int:
        """Searches the end of the game for every hand the opponent may hold."""
        size = knowledge.opponent_hand_size
        if comb(len(knowledge.unseen), size) <= SEARCH_HANDS:
            hands = combinations(sorted(knowledge.unseen), size)
        else:
            hands = sample_hands(status, knowledge, SEARCH_SAMPLES)
        values = self.search_hands(status, hands, sorted(status.hand))
        return max(values, key=lambda c: (values[c], -c))

    def search_hands(self, status: sweepstone.Status, hands: Iterable, cards: list[int]) -> dict[int, float]:
        """The average value of each of `cards` over the opponent's `hands`.

        The value is the points we capture minus alpha times the opponent's.
        When the time is up, the average is over the hands searched so far;
        if there is none, `Timeout` is raised.
        """
        total = dict.fromkeys(cards, 0.0)
        done = 0
        for theirs in hands:
            root = search.from_hands(status.table, status.hand, set(theirs))
            try:
                _, values = self.searcher.best_move(root, cards)
            except search.Timeout:
                if not done:
                    raise
                break
            for card, scores in values.items():
                total[card] += self.searcher.utility(scores, search.US)
            done += 1
        return {card: total[card] / done for card in cards}

    def look_ahead(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> int:
        """Plays the card with the best balance; on a tie, the smallest."""
        balance = self.balance(status, knowledge)
        return max(balance, key=lambda c: (balance[c], -c))

    def balance(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> dict[int, float]:
        """The balance of gain, risk and future of each card in our hand."""
        deck = status.deck
        table = frozenset(status.table)
        unseen = list(knowledge.unseen)

        def value(card: int) -> float:
            gain = rules.gain(deck, table, card)
            after = rules.table_after(table, card)
            # The opponent's reply: its best card, on average over its hands
            replies = [rules.gain(deck, after, c) for c in unseen]
            risk = tracker.expected_best(replies, knowledge.opponent_hand_size)
            # Our next move: the best capture of the cards we keep
            future = max((rules.gain(deck, after, c) for c in status.hand if c != card), default=0)
            return gain - RISK_WEIGHT * risk + FUTURE_WEIGHT * max(0, future)

        return {card: value(card) for card in status.hand}


def sample_hands(status: sweepstone.Status, knowledge: tracker.Knowledge, count: int) -> list[list[int]]:
    """Random hands the opponent may hold, the same each time the game is here."""
    rng = random.Random(str(status.history))
    unseen = sorted(knowledge.unseen)
    return [rng.sample(unseen, knowledge.opponent_hand_size) for _ in range(count)]
