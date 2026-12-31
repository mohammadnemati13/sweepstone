"""Midnight Owl: a Sweepstone player.

The player looks one move ahead: for every card in its hand it weighs the
points the card captures now, the points the opponent is expected to
capture in reply, over all the hands it may hold, and the points we could
capture on our next move, if the opponent leaves the table alone. On a tie,
it plays the smallest card.

Near the end, once at most 10 cards are left in the two hands, the player
searches the rest of the game exhaustively. When no card was discarded, the
opponent's hand is known, and there is one search; otherwise, if the unseen
cards allow at most 10 hands for the opponent, the player searches each of
them and plays the card that is best on average, and if they allow more, it
searches a sample of 10 of them. Against the Oracle of Phantom Hands, most
of the points we lost were lost in the last quarter of the game, with many
unseen cards: the sample won them back. One search memo is kept for the
whole game, and the player falls back on the look-ahead if the
search runs out of time.

The opponent's hand is guessed from its moves: an unseen card that would
have captured more than the card the opponent played, on the same table,
is probably not in its hand, and weighs less, in the expected reply and in
the hands searched at the end.

The engine is in `owl/`: the rules, the card tracking, the guess of the
opponent's hand and the expected reply, and the search.

Time: the limit is 2 s per move, on a machine that may be slower than ours.
The search stops at a deadline counted from the start of the move. The
garbage collector is turned off: now and then it ran a full collection over
the million cached captures, which stopped a move for up to 0.35 s. The
player makes almost no reference cycles, so reference counting alone frees
its memory.
"""

import gc
import random
import time
from itertools import combinations
from math import comb, prod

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
# The most hands the opponent may hold for which the end is searched (with
# no card discarded, there is only one)
SEARCH_HANDS = 10
# The hands sampled when the opponent may hold more than SEARCH_HANDS
SEARCH_SAMPLES = 10
# The factor of the chance that the opponent holds an unseen card, for each
# of its moves that this card would have beaten: 1 makes no guess, and None
# uses the opponent's own rate of leaving a better capture (tried: no
# better than a strong fixed factor)
HAND_EVIDENCE = 0.01


class Player(sweepstone.Player):
    NAME = "Midnight Owl"
    AUTHOR = "Mohammad Nemati"
    POLITO_ID = "s360056"

    def __init__(self) -> None:
        super().__init__()
        self.searcher: search.Search | None = None

    def game_start(self, status: sweepstone.Status) -> None:
        """Starts a new search memo, and turns off the garbage collector."""
        gc.disable()
        self.searcher = search.Search(status.deck, alpha=SEARCH_ALPHA, exhaustive=SEARCH_EXHAUSTIVE)

    def play(self, status: sweepstone.Status) -> int:
        """Searches the end of the game if few hands are possible, else looks ahead."""
        deadline = time.perf_counter() + SEARCH_TIME
        knowledge = tracker.analyze(status)
        size = knowledge.opponent_hand_size
        if size and len(status.hand) + size <= SEARCH_EXHAUSTIVE:
            if self.searcher is None:
                self.searcher = search.Search(status.deck, alpha=SEARCH_ALPHA, exhaustive=SEARCH_EXHAUSTIVE)
            # The same search for the whole game: its memo already holds the
            # positions searched on our last moves
            self.searcher.deadline = deadline
            try:
                return self.endgame(status, knowledge)
            except search.Timeout:
                pass
        return self.look_ahead(status, knowledge)

    def endgame(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> int:
        """Searches the end of the game for every hand the opponent may hold.

        Each card gets its average value over the hands: the points we
        capture to the end minus alpha times the opponent's.
        """
        searcher = self.searcher
        unseen = sorted(knowledge.unseen)
        size = knowledge.opponent_hand_size
        weights = tracker.hand_weights(knowledge, status.deck, HAND_EVIDENCE)
        if comb(len(unseen), size) <= SEARCH_HANDS:
            # Every hand, with its chance from the weights of its cards
            hands = [(hand, prod(weights[c] for c in hand)) for hand in combinations(unseen, size)]
        else:
            # Too many hands: a sample, drawn by the weights, the same each
            # time the game is here
            rng = random.Random(str(status.history))
            hands = [(draw(rng, weights, size), 1.0) for _ in range(SEARCH_SAMPLES)]
        total = dict.fromkeys(status.hand, 0.0)
        for theirs, chance in hands:
            root = search.from_hands(status.table, status.hand, set(theirs))
            _, values = searcher.best_move(root)
            for card, scores in values.items():
                total[card] += chance * searcher.utility(scores, search.US)
        return max(total, key=lambda c: (total[c], -c))

    def look_ahead(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> int:
        """Plays the card with the best balance of gain, risk and future."""
        deck = status.deck
        table = frozenset(status.table)
        unseen = list(knowledge.unseen)
        weights = tracker.hand_weights(knowledge, deck, HAND_EVIDENCE)
        guessed = any(weights[c] < 1.0 for c in unseen)
        chances = [weights[c] for c in unseen]

        def key(card: int) -> tuple[float, int]:
            gain = rules.gain(deck, table, card)
            after = rules.table_after(table, card)
            # The opponent's reply: its best card, on average over its hands
            replies = [rules.gain(deck, after, c) for c in unseen]
            if guessed:
                risk = tracker.expected_best_weighted(replies, chances, knowledge.opponent_hand_size)
            else:
                risk = tracker.expected_best(replies, knowledge.opponent_hand_size)
            # Our next move: the best capture of the cards we keep
            future = max((rules.gain(deck, after, c) for c in status.hand if c != card), default=0)
            value = gain - RISK_WEIGHT * risk + FUTURE_WEIGHT * max(0, future)
            # On a tie, the smallest card
            return (value, -card)

        return max(status.hand, key=key)


def draw(rng: random.Random, weights: dict[int, float], size: int) -> list[int]:
    """Draws `size` different cards, each by its weight among those left."""
    cards = sorted(weights)
    left = [weights[c] for c in cards]
    hand = []
    for _ in range(size):
        i = rng.choices(range(len(cards)), weights=left)[0]
        hand.append(cards.pop(i))
        left.pop(i)
    return hand
