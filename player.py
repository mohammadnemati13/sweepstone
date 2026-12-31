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
whole game, and the player falls back on the look-ahead if the
search runs out of time.

The opponent's hand can also be guessed from its moves: an unseen card that
would have captured more than the card the opponent played, on the same
table, is probably not in its hand. The guess is turned off (`HAND_EVIDENCE`
is 1): on hundreds of deals it gained nothing measurable. The weights below
were tuned on some deals and checked on others, against several opponents.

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
# The factor of the chance that the opponent holds an unseen card, for each
# of its moves that this card would have beaten: 1 makes no guess, and None
# uses the opponent's own rate of leaving a better capture (tried: no guess,
# strong or weak, was measurably better than none)
HAND_EVIDENCE = 1.0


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
        weights = tracker.hand_weights(knowledge, status.deck, HAND_EVIDENCE)
        rng = random.Random(str(status.history))
        samples = 1 if knowledge.opponent_hand_known else MIDDLE_SAMPLES
        total = dict.fromkeys(cards, 0.0)
        for _ in range(samples):
            theirs = draw(rng, weights, knowledge.opponent_hand_size)
            root = search.from_hands(status.table, status.hand, set(theirs))
            _, values = self.searcher.best_move(root, cards)
            for card, scores in values.items():
                total[card] += self.searcher.utility(scores, search.US)
        return max(cards, key=lambda c: (total[c] / samples + LOOK_AHEAD_WEIGHT * balance[c], -c))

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
        """Plays the card with the best balance; on a tie, the smallest."""
        balance = self.balance(status, knowledge)
        return max(balance, key=lambda c: (balance[c], -c))

    def balance(self, status: sweepstone.Status, knowledge: tracker.Knowledge) -> dict[int, float]:
        """The balance of gain, risk and future of each card in our hand."""
        deck = status.deck
        table = frozenset(status.table)
        unseen = list(knowledge.unseen)
        weights = tracker.hand_weights(knowledge, deck, HAND_EVIDENCE)
        guessed = any(weights[c] < 1.0 for c in unseen)
        chances = [weights[c] for c in unseen]

        def value(card: int) -> float:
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
            return gain - RISK_WEIGHT * risk + FUTURE_WEIGHT * max(0, future)

        return {card: value(card) for card in status.hand}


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
