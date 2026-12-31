"""The tests of Midnight Owl: its engine, `owl/`, its use of time, and its safety.

Run from `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
"""

import gc
import itertools
import random
import sys
import time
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


def test_player_uses_the_hands_searched_before_the_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    # The time is up on the third hand: the values are the average of two
    owl = player.Player()
    status = status_without_discards()
    owl.game_start(status)
    hands = [[2, 3, 5, 7, 10]] * 3
    cards = sorted(status.hand)
    whole = owl.search_hands(status, hands[:2], cards)
    search_one, calls = owl.searcher.best_move, []

    def best_move(root, cards):
        calls.append(root)
        if len(calls) == 3:
            raise search.Timeout
        return search_one(root, cards)

    monkeypatch.setattr(owl.searcher, "best_move", best_move)
    assert owl.search_hands(status, hands, cards) == whole
    assert len(calls) == 3


# --- Safety ------------------------------------------------------------------


def play_game(num_cards: int, each: int, seed: int) -> list[float]:
    """Midnight Owl against a random player; returns the time of each move."""
    rng = random.Random(seed)
    deck = {c: rules.card_value(c) for c in range(1, num_cards + 1)}
    cards = rng.sample(sorted(deck), 2 * each)
    ours, theirs = set(cards[:each]), set(cards[each:])
    table: set[int] = set()
    history: list[int] = []
    times = []
    owl = player.Player()
    owl.game_start(sweepstone.Status(set(), set(ours), [], set(), dict(deck), None, None, None))
    for turn in range(2 * each):
        if turn % 2 == 0:
            status = sweepstone.Status(set(table), set(ours), list(history), set(), dict(deck), None, None, None)
            start = time.perf_counter()
            card = owl.play(status)
            times.append(time.perf_counter() - start)
            assert type(card) is int and card in ours
            ours.remove(card)
        else:
            card = rng.choice(sorted(theirs))
            theirs.remove(card)
        history.append(card)
        table = set(rules.table_after(frozenset(table), card))
    assert not ours and not theirs
    return times


@pytest.mark.parametrize("num_cards, each", [(10, 5), (10, 3), (11, 3), (50, 13), (100, 50), (100, 25)])
def test_every_move_is_legal_and_in_time(num_cards: int, each: int) -> None:
    # The limit is 2 s, on a machine that may be slower than ours
    assert max(play_game(num_cards, each, seed=1)) < 1.5


@pytest.mark.parametrize("search_time", [-1.0, 0.002])
def test_every_move_is_legal_when_the_time_runs_out(monkeypatch: pytest.MonkeyPatch, search_time: float) -> None:
    monkeypatch.setattr(player, "SEARCH_TIME", search_time)
    for seed in range(5):
        play_game(60, 20, seed)


@pytest.mark.parametrize("error", [ValueError, MemoryError, RecursionError])
def test_an_error_in_the_engine_plays_the_best_capture(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, error: type
) -> None:
    def broken(*args):
        raise error

    monkeypatch.setattr(tracker, "analyze", broken)
    # On {4, 12}, 16 takes both cards; 1 and 5 take nothing
    status = sweepstone.Status({4, 12}, {1, 5, 16}, [4, 12], set(), dict(DECK20), None, None, None)
    assert player.Player().play(status) == 16
    # The error is not hidden: it is printed
    assert error.__name__ in capsys.readouterr().err
    play_game(30, 10, seed=2)


def test_an_illegal_card_of_the_engine_is_not_played(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(player.Player, "choose", lambda self, status: 99)
    play_game(30, 10, seed=3)


def test_the_smallest_card_when_everything_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args):
        raise ValueError

    monkeypatch.setattr(tracker, "analyze", broken)
    monkeypatch.setattr(sweepstone, "determine_capture", broken)
    status = sweepstone.Status({4, 12}, {3, 5, 16}, [4, 12], set(), dict(DECK20), None, None, None)
    assert player.Player().play(status) == 3
