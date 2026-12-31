"""The tests of Midnight Owl: its engine, `owl/`, and its use of time.

Run from `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
"""

import gc
import itertools
import random
import sys
from math import prod
from pathlib import Path

import pytest
import sweepstone

# The submission directory, as the framework does before loading player.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import player  # noqa: E402
from owl import rules, search, tracker  # noqa: E402

# --- Rules ---------------------------------------------------------------------


# The values of the first 15 cards, from docs/rules.md
FIRST_VALUES = [1, -4, -3, 8, -5, 6, -7, 16, 9, 10, -11, 12, -13, 14, 15]


# --- card values -------------------------------------------------------------


def test_first_card_values() -> None:
    assert [rules.card_value(c) for c in range(1, 16)] == FIRST_VALUES


@pytest.mark.parametrize("card, value", [(32, 64), (64, 128), (97, -97), (100, 100), (91, 91)])
def test_card_values_beyond_the_table(card: int, value: int) -> None:
    # 32 and 64 are powers of two, 97 is prime, 91 = 7 * 13 is not
    assert rules.card_value(card) == value


@pytest.mark.parametrize("n, prime", [(0, False), (1, False), (2, True), (9, False), (49, False), (89, True)])
def test_is_prime(n: int, prime: bool) -> None:
    assert rules.is_prime(n) is prime


# --- captures: the example of docs/rules.md ----------------------------------


def test_example_of_the_rules() -> None:
    # {1, 9} and {2, 8} both use 2 cards: {1, 9} has the smallest card
    table = frozenset({1, 2, 3, 4, 5, 8, 9})
    assert rules.capture(table, 10) == {1, 9, 10}


def test_fewest_cards_win() -> None:
    # 6 = 1 + 5 = 1 + 2 + 3: two cards beat three
    assert rules.capture(frozenset({1, 2, 3, 5}), 6) == {1, 5, 6}
    # 7 = 2 + 5 = 1 + 2 + 4: two cards beat three, even without the 1
    assert rules.capture(frozenset({1, 2, 4, 5}), 7) == {2, 5, 7}


def test_no_capture() -> None:
    assert rules.capture(frozenset(), 5) == frozenset()
    assert rules.capture(frozenset({4, 6}), 5) == frozenset()
    assert rules.capture(frozenset({10, 20}), 5) == frozenset()


def test_capture_of_a_single_equal_card() -> None:
    assert rules.capture(frozenset({3, 7}), 7) == {7}


def test_capture_of_the_whole_table() -> None:
    assert rules.capture(frozenset({1, 2, 3, 4}), 10) == {1, 2, 3, 4, 10}


# --- table_after and gain ----------------------------------------------------


def test_table_after_a_capture() -> None:
    assert rules.table_after(frozenset({1, 2, 3, 4, 5, 8, 9}), 10) == {2, 3, 4, 5, 8}


def test_table_after_no_capture() -> None:
    assert rules.table_after(frozenset({4, 6}), 5) == {4, 5, 6}


def test_gain() -> None:
    deck = {c: rules.card_value(c) for c in range(1, 11)}
    # {1, 9, 10}: 1 + 9 + 10
    assert rules.gain(deck, frozenset({1, 2, 3, 4, 5, 8, 9}), 10) == 20
    assert rules.gain(deck, frozenset({4, 6}), 5) == 0


# --- against the framework ---------------------------------------------------


def test_same_as_determine_capture() -> None:
    rng = random.Random(2026)
    for _ in range(5_000):
        size = rng.randint(1, 100)
        table = set(rng.sample(range(1, size + 1), rng.randint(0, min(size, 25))))
        card = rng.randint(1, 100)
        table.discard(card)
        expected = sweepstone.determine_capture(table, card)
        assert set(rules.capture(frozenset(table), card)) == expected, (sorted(table), card)


def test_cache_returns_the_same_result() -> None:
    table = frozenset({1, 2, 3, 4, 5, 8, 9})
    first = rules.capture(table, 10)
    assert rules.capture(table, 10) is first

# --- Card tracking -------------------------------------------------------------


DECK12 = {c: rules.card_value(c) for c in range(1, 13)}


def make_status(hand: set[int], history: list[int]) -> sweepstone.Status:
    """A status as the framework gives it in the competition: no hidden cards."""
    return sweepstone.Status(
        table=set(),  # not used by the tracker
        hand=hand,
        history=history,
        captured=set(),  # not used by the tracker
        deck=DECK12,
        discarded=None,
        opponent_hand=None,
        opponent_captured=None,
    )


def test_start_of_the_game() -> None:
    k = tracker.analyze(make_status({1, 2, 3, 4, 5}, []))
    assert k.we_started
    assert k.opponent_hand_size == 5
    assert k.unseen == {6, 7, 8, 9, 10, 11, 12}
    assert k.discarded_count == 2


def test_opponent_capture_is_rebuilt() -> None:
    # The opponent plays 4, we play 6, the opponent plays 10 and takes 4 + 6
    k = tracker.analyze(make_status({1, 2, 3}, [4, 6, 10]))
    assert not k.we_started
    assert k.opponent_played == (4, 10)
    assert k.opponent_captured == {4, 6, 10}
    assert k.opponent_score == 8 + 6 + 10
    assert k.our_captured == frozenset()
    assert k.our_score == 0
    # 4 cards each: the opponent has played 2
    assert k.opponent_hand_size == 2
    assert k.unseen == {5, 7, 8, 9, 11, 12}
    assert k.discarded_count == 4
    assert not k.opponent_hand_known


def test_our_capture_is_rebuilt() -> None:
    # We play 3, the opponent plays 9, we play 12 and take 3 + 9; the
    # opponent plays 2, which stays on the table
    k = tracker.analyze(make_status({1}, [3, 9, 12, 2]))
    assert k.we_started
    assert k.our_captured == {3, 9, 12}
    assert k.our_score == -3 + 9 + 12
    assert k.opponent_captured == frozenset()
    assert k.opponent_played == (9, 2)
    assert k.opponent_hand_size == 1


def test_known_hand_without_discards() -> None:
    # 12 cards, 6 each, none discarded: the unseen cards are the opponent's
    k = tracker.analyze(make_status({1, 2, 3, 4, 5, 6}, []))
    assert k.unseen == {7, 8, 9, 10, 11, 12}
    assert k.discarded_count == 0
    assert k.opponent_hand_known

# --- Expected best reply -------------------------------------------------------


def best_brute_force(values: list[int], hand_size: int) -> float:
    """The mean of the best value over every possible hand."""
    hands = list(itertools.combinations(values, hand_size))
    return sum(max(hand) for hand in hands) / len(hands)


def test_whole_hand_is_the_best() -> None:
    assert tracker.expected_best([3, 9, -2], 3) == 9
    assert tracker.expected_best([3, 9, -2], 5) == 9


def test_one_card_is_the_mean() -> None:
    assert tracker.expected_best([0, 10, 20], 1) == pytest.approx(10)


def test_empty() -> None:
    assert tracker.expected_best([], 3) == 0
    assert tracker.expected_best([1, 2], 0) == 0


def test_two_of_three() -> None:
    # Hands {0, 10}, {0, 20}, {10, 20}: bests 10, 20, 20
    assert tracker.expected_best([0, 10, 20], 2) == pytest.approx(50 / 3)


def test_same_as_best_brute_force() -> None:
    rng = random.Random(9)
    for _ in range(300):
        n = rng.randint(1, 8)
        k = rng.randint(1, n)
        values = [rng.randint(-20, 40) for _ in range(n)]
        assert tracker.expected_best(values, k) == pytest.approx(best_brute_force(values, k))

# --- Guessing the opponent's hand ---------------------------------------------


DECK12 = {c: rules.card_value(c) for c in range(1, 13)}


def status_after_a_weak_move() -> sweepstone.Status:
    # The opponent played 3, we played 5, then it played 1 on {3, 5}, where
    # an 8 would have captured both: so it probably holds no 8
    return sweepstone.Status({1, 3, 5}, {2, 7, 9}, [3, 5, 1], set(), dict(DECK12), None, None, None)


def test_a_card_that_would_have_captured_more_weighs_less() -> None:
    k = tracker.analyze(status_after_a_weak_move())
    weights = tracker.hand_weights(k, DECK12, 0.5)
    assert weights[8] == 0.5
    assert weights[4] == weights[6] == 1.0


def test_no_guess_when_the_hand_is_known() -> None:
    deck = {c: rules.card_value(c) for c in range(1, 7)}
    status = sweepstone.Status({1, 3, 5}, {2, 6}, [3, 5, 1], set(), deck, None, None, None)
    k = tracker.analyze(status)
    assert k.opponent_hand_known
    assert set(tracker.hand_weights(k, status.deck, 0.5).values()) == {1.0}


def play_against(choose, seed: int) -> sweepstone.Status:
    """A 30-card game where we play at random and the opponent with `choose`."""
    rng = random.Random(seed)
    deck = {c: rules.card_value(c) for c in range(1, 31)}
    cards = rng.sample(range(1, 31), 24)
    ours, theirs = set(cards[:12]), set(cards[12:])
    table: rules.Table = frozenset()
    history = []
    for _ in range(10):
        for hand, pick in ((ours, lambda h: rng.choice(sorted(h))), (theirs, lambda h: choose(deck, table, h))):
            card = pick(hand)
            hand.remove(card)
            history.append(card)
            table = rules.table_after(table, card)
    return sweepstone.Status(set(table), ours, history, set(), deck, None, None, None)


def test_leave_rate_tells_a_greedy_opponent_from_a_bad_one() -> None:
    def greedy(deck, table, hand):
        return max(hand, key=lambda c: (rules.gain(deck, table, c), -c))

    def worst(deck, table, hand):
        return min(hand, key=lambda c: (rules.gain(deck, table, c), c))

    for seed in range(5):
        for choose, low in ((greedy, True), (worst, False)):
            status = play_against(choose, seed)
            rate = tracker.leave_rate(tracker.analyze(status), status.deck)
            assert (rate < 0.5) == low


def test_weighted_best_with_equal_weights_is_exact() -> None:
    rng = random.Random(4)
    for _ in range(200):
        n = rng.randint(1, 10)
        k = rng.randint(1, n)
        values = [rng.randint(-20, 40) for _ in range(n)]
        expected = tracker.expected_best(values, k)
        assert tracker.expected_best_weighted(values, [0.3] * n, k) == pytest.approx(expected)


def test_weighted_best_is_the_weighted_mean_over_the_hands() -> None:
    rng = random.Random(5)
    for _ in range(200):
        n = rng.randint(1, 7)
        k = rng.randint(1, n)
        values = [rng.randint(-20, 40) for _ in range(n)]
        weights = [rng.choice([1.0, 0.5, 0.25, 0.0]) for _ in range(n)]
        hands = [(prod(weights[i] for i in h), max(values[i] for i in h)) for h in itertools.combinations(range(n), k)]
        total = sum(w for w, _ in hands)
        if total == 0:
            continue
        expected = sum(w * v for w, v in hands) / total
        assert tracker.expected_best_weighted(values, weights, k) == pytest.approx(expected)


# --- State and search ----------------------------------------------------------


DECK20 = {c: rules.card_value(c) for c in range(1, 21)}


def test_play_a_capture() -> None:
    s = search.from_hands({1, 9}, {10, 3}, {4, 5})
    after = s.play(10, DECK20)
    assert after.table == frozenset()
    assert after.hands == (frozenset({3}), frozenset({4, 5}))
    assert after.scores == (1 + 9 + 10, 0)
    assert after.to_move == search.THEM


def test_play_without_capture() -> None:
    s = search.from_hands({4}, {3}, {7})
    after = s.play(3, DECK20)
    assert after.table == {3, 4}
    assert after.scores == (0, 0)
    # The opponent's 7 then takes 3 + 4: 7 is prime, 3 is prime, 4 is 8 points
    last = after.play(7, DECK20)
    assert last.scores == (0, -7 - 3 + 8)
    assert last.is_over()


def test_takes_the_obvious_capture() -> None:
    # 16 takes 4 + 12 now: 32 + 8 + 12 points. Playing 1 first would let
    # the opponent's 5 take 1 + 4, and then 16 would capture nothing
    s = search.from_hands({4, 12}, {16, 1}, {5, 2})
    card, _ = search.Search(DECK20).best_move(s)
    assert card == 16


def maxn_brute_force(s: search.State, alpha: float) -> tuple[float, float]:
    """max^n to the end of the game, without pruning or memo."""
    if s.is_over():
        return s.scores
    side = s.to_move
    results = [maxn_brute_force(s.play(c, DECK20), alpha) for c in sorted(s.moves())]
    return max(results, key=lambda r: r[side] - alpha * r[1 - side])


def test_exhaustive_search_is_exact() -> None:
    rng = random.Random(10)
    for _ in range(40):
        cards = rng.sample(range(1, 21), 8)
        table = set(cards[:2])
        s = search.from_hands(table, set(cards[2:5]), set(cards[5:8]))
        searcher = search.Search(DECK20, alpha=0.5, exhaustive=10)
        card, values = searcher.best_move(s)
        expected = maxn_brute_force(s, 0.5)
        assert values[card] == expected


def test_memo_is_kept_from_one_move_to_the_next() -> None:
    # The memo holds the points still to come, so a position reached after
    # two moves gets the same values from the old search as from a new one
    rng = random.Random(3)
    for _ in range(20):
        cards = rng.sample(range(1, 21), 10)
        s = search.from_hands(set(cards[:2]), set(cards[2:6]), set(cards[6:10]))
        kept = search.Search(DECK20, alpha=0.5, exhaustive=10)
        first, _ = kept.best_move(s)
        reply = min(s.play(first, DECK20).moves())
        later = search.from_hands(set(s.play(first, DECK20).play(reply, DECK20).table), s.hands[0] - {first}, s.hands[1] - {reply})
        fresh = search.Search(DECK20, alpha=0.5, exhaustive=10)
        assert kept.best_move(later) == fresh.best_move(later)


def test_search_credits_the_next_captures_where_it_stops() -> None:
    # One move deep: we play 2, which captures nothing. On {2, 4, 6} our 10
    # could then take 4 + 6, and the opponent's 8 could take 2 + 6
    s = search.from_hands({4, 6}, {2, 10}, {8, 1})
    searcher = search.Search(DECK20, alpha=0.5, depth=1, exhaustive=0, leaf=0.5)
    _, values = searcher.best_move(s, [2])
    assert list(values) == [2]
    assert values[2] == (0.5 * (10 + 8 + 6), 0.5 * (16 - 4 + 6))


# --- Middle of the game ------------------------------------------------------


def test_middle_searches_the_same_hands_each_time() -> None:
    # 40 cards, 12 each: far from the end, with an opponent's hand unknown
    deck = {c: rules.card_value(c) for c in range(1, 41)}
    cards = random.Random(5).sample(range(1, 41), 12)
    status = sweepstone.Status(set(), set(cards), [], set(), deck, None, None, None)
    moves = set()
    for _ in range(2):
        owl = player.Player()
        owl.game_start(status)
        moves.add(owl.middle(status, tracker.analyze(status)))
        assert owl.play(status) in moves
    assert len(moves) == 1
    assert moves <= status.hand


def test_middle_sets_a_trap_that_only_we_can_take() -> None:
    # On {12}, our 8 makes 12 + 8 = 20, and only our 20 takes both: no
    # single card of the opponent does
    deck = {c: rules.card_value(c) for c in range(1, 31)}
    hand = {3, 7, 8, 11, 17, 20}
    status = sweepstone.Status({12}, hand, [12], set(), deck, None, None, None)
    owl = player.Player()
    owl.game_start(status)
    assert owl.play(status) == 8


# --- Endgame -----------------------------------------------------------------


DECK8 = {c: rules.card_value(c) for c in range(1, 9)}


def test_endgame_with_a_known_hand_is_the_search() -> None:
    owl = player.Player()
    status = sweepstone.Status(set(), {1, 4, 6, 8, 9}, [], set(), dict(DECK10), None, None, None)
    owl.game_start(status)
    root = search.from_hands(set(), {1, 4, 6, 8, 9}, {2, 3, 5, 7, 10})
    card, _ = search.Search(DECK10, alpha=player.SEARCH_ALPHA, exhaustive=10).best_move(root)
    assert owl.endgame(status, tracker.analyze(status)) == card


def test_endgame_averages_over_the_hidden_hands() -> None:
    # 8 cards, 3 each, 2 discarded: the opponent holds 3 of the 5 unseen
    # cards, so it may hold 10 hands
    owl = player.Player()
    status = sweepstone.Status(set(), {2, 5, 8}, [], set(), dict(DECK8), None, None, None)
    owl.game_start(status)
    total = dict.fromkeys(status.hand, 0.0)
    for theirs in itertools.combinations([1, 3, 4, 6, 7], 3):
        fresh = search.Search(DECK8, alpha=player.SEARCH_ALPHA, exhaustive=10)
        _, values = fresh.best_move(search.from_hands(set(), {2, 5, 8}, set(theirs)))
        for card, scores in values.items():
            total[card] += fresh.utility(scores, search.US)
    expected = max(total, key=lambda c: (total[c], -c))
    assert owl.endgame(status, tracker.analyze(status)) == expected
    assert owl.play(status) == expected



def test_endgame_samples_the_hands_when_there_are_too_many() -> None:
    # 20 cards, 3 each, 14 discarded: 680 hands, more than SEARCH_HANDS, so
    # SEARCH_SAMPLES of them are searched, the same ones each time
    deck = {c: rules.card_value(c) for c in range(1, 21)}
    status = sweepstone.Status(set(), {2, 9, 16}, [], set(), deck, None, None, None)
    moves = set()
    for _ in range(3):
        owl = player.Player()
        owl.game_start(status)
        moves.add(owl.endgame(status, tracker.analyze(status)))
    assert len(moves) == 1
    assert moves <= status.hand


# --- Time --------------------------------------------------------------------


DECK10 = {c: rules.card_value(c) for c in range(1, 11)}


def status_without_discards() -> sweepstone.Status:
    """The first move of a 10-card game: the opponent holds the other 5 cards."""
    return sweepstone.Status(set(), {1, 4, 6, 8, 9}, [], set(), dict(DECK10), None, None, None)


def test_search_stops_at_the_deadline() -> None:
    s = search.from_hands(set(), {1, 4, 6, 8, 9}, {2, 3, 5, 7, 10})
    searcher = search.Search(DECK10, alpha=0.5, exhaustive=10, deadline=0.0)
    with pytest.raises(search.Timeout):
        searcher.best_move(s)


def test_player_falls_back_on_the_look_ahead(monkeypatch: pytest.MonkeyPatch) -> None:
    # No time at all for the search: the move comes from the look-ahead
    monkeypatch.setattr(player, "SEARCH_TIME", -1.0)
    owl = player.Player()
    status = status_without_discards()
    expected = owl.look_ahead(status, tracker.analyze(status))
    assert owl.play(status) == expected


def test_player_turns_off_the_garbage_collector() -> None:
    gc.enable()
    try:
        player.Player().game_start(status_without_discards())
        assert not gc.isenabled()
    finally:
        gc.enable()
