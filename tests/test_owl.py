"""The tests of Midnight Owl: its rules, its search, its use of time, and its safety.

Run from `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
"""

import gc
import itertools
import math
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

PRIMES = {n for n in range(2, 101) if all(n % d for d in range(2, n))}
POWERS_OF_TWO = {2, 4, 8, 16, 32, 64}


def make_deck(size: int) -> dict[int, int]:
    """The deck of `size` cards, with their values as in docs/rules.md."""
    return {c: c * (2 if c in POWERS_OF_TWO else 1) * (-1 if c in PRIMES else 1) for c in range(1, size + 1)}


def make_status(size: int, hand: set[int], history: list[int] | None = None, table: set[int] | None = None) -> sweepstone.Status:
    """A status as in the competition, with nothing about the hidden cards."""
    return sweepstone.Status(set(table or ()), set(hand), list(history or ()), set(), make_deck(size), None, None, None)


# --- Rules: the same as the framework ----------------------------------------


def test_example_of_the_rules() -> None:
    # {1, 9} and {2, 8} both use 2 cards: {1, 9} has the smallest card
    table = frozenset({1, 2, 3, 4, 5, 8, 9})
    assert rules.capture(table, 10) == {1, 9, 10}
    assert rules.gain(make_deck(10), table, 10) == 1 + 9 + 10


def test_same_as_determine_capture() -> None:
    rng = random.Random(2026)
    for _ in range(5_000):
        size = rng.randint(1, 100)
        table = set(rng.sample(range(1, size + 1), rng.randint(0, min(size, 25))))
        card = rng.randint(1, 100)
        table.discard(card)
        expected = sweepstone.determine_capture(table, card)
        assert set(rules.capture(frozenset(table), card)) == expected, (sorted(table), card)
        after = table - expected if expected else table | {card}
        assert rules.table_after(frozenset(table), card) == after


def test_state_follows_the_rules_for_a_whole_game() -> None:
    rng = random.Random(4)
    deck = make_deck(40)
    cards = rng.sample(range(1, 41), 30)
    state = search.from_hands(set(), set(cards[:15]), set(cards[15:]))
    table: set[int] = set()
    scores = [0, 0]
    for turn in range(30):
        assert state.to_move == turn % 2
        card = rng.choice(sorted(state.moves()))
        captured = sweepstone.determine_capture(table, card)
        scores[turn % 2] += sum(deck[c] for c in captured)
        table = table - captured if captured else table | {card}
        state = state.play(card, deck)
        assert (state.table, state.scores) == (table, tuple(scores))
    assert state.is_over()


# --- Hidden cards ------------------------------------------------------------


def test_opponent_hand_size_and_unseen_cards() -> None:
    # The opponent moved first: 4 cards each, and it has played 2 of them
    k = tracker.analyze(make_status(12, {1, 2, 3}, [4, 6, 10]))
    assert k.opponent_hand_size == 2
    assert k.unseen == {5, 7, 8, 9, 11, 12}
    assert not k.opponent_hand_known
    # We moved first, and no card was discarded: the unseen cards are its hand
    k = tracker.analyze(make_status(6, {1, 2}, [3, 4]))
    assert k.opponent_hand_size == 2
    assert k.unseen == {5, 6}
    assert k.opponent_hand_known


def test_a_card_left_by_the_opponent_makes_its_trap_likely() -> None:
    # On {12} the opponent left 8: only 20 captures both. We left the 12, so
    # a card that takes it alone would be no sign
    k = tracker.analyze(make_status(24, {1, 2, 3}, [12, 8], {12, 8}), trap_weight=3.0)
    assert {c for c, weight in k.weights.items() if weight == 3.0} == {20}
    # We left both cards, as the opponent played 24 on another table
    k = tracker.analyze(make_status(24, {1, 2, 3}, [12, 24, 8, 23], {12, 8}), trap_weight=3.0)
    assert set(k.weights.values()) == {1.0}


def test_likely_cards_are_sampled_more_often() -> None:
    status = make_status(40, set(range(1, 7)), [12, 8], {12, 8})
    counts = [
        sum(20 in hand for hand in player.sample_hands(status, tracker.analyze(status, weight), 2_000)) for weight in (1.0, 3.0)
    ]
    # 6 of the 32 unseen cards are in its hand
    assert counts[0] == pytest.approx(2_000 * 6 / 32, rel=0.15)
    assert counts[1] > 2 * counts[0]


def test_expected_best_is_the_mean_over_all_hands() -> None:
    assert tracker.expected_best([], [], 3) == tracker.expected_best([1, 2], [1, 1], 0) == 0
    rng = random.Random(9)
    for _ in range(300):
        values = [rng.randint(-20, 40) for _ in range(rng.randint(1, 8))]
        weights = [rng.choice([1.0, 3.0]) for _ in values]
        size = rng.randint(1, len(values))
        hands = list(itertools.combinations(range(len(values)), size))
        chances = [math.prod(weights[i] for i in hand) for hand in hands]
        mean = sum(c * max(values[i] for i in hand) for c, hand in zip(chances, hands)) / sum(chances)
        assert tracker.expected_best(values, weights, size) == pytest.approx(mean)


# --- Search ------------------------------------------------------------------


def brute_force(state: search.State, deck: dict[int, int], alpha: float) -> tuple[float, float]:
    """max^n to the end of the game, without pruning or memo."""
    if state.is_over():
        return state.scores
    side = state.to_move
    results = [brute_force(state.play(c, deck), deck, alpha) for c in sorted(state.moves())]
    return max(results, key=lambda r: r[side] - alpha * r[1 - side])


def test_exhaustive_search_is_exact() -> None:
    rng = random.Random(10)
    deck = make_deck(20)
    for _ in range(40):
        cards = rng.sample(range(1, 21), 8)
        state = search.from_hands(set(cards[:2]), set(cards[2:5]), set(cards[5:8]))
        card, values = search.Search(deck, alpha=0.5).best_move(state)
        assert values[card] == brute_force(state, deck, 0.5)


def test_memo_is_used_on_the_next_move() -> None:
    rng = random.Random(3)
    deck = make_deck(20)
    for _ in range(20):
        cards = rng.sample(range(1, 21), 10)
        state = search.from_hands(set(cards[:2]), set(cards[2:6]), set(cards[6:10]))
        kept = search.Search(deck, alpha=0.5)
        card, _ = kept.best_move(state)
        after = state.play(card, deck)
        after = after.play(min(after.moves()), deck)
        later = search.from_hands(set(after.table), set(after.hands[0]), set(after.hands[1]))
        size = len(kept.memo)
        # The same values as a new search, with no new position searched
        assert kept.best_move(later) == search.Search(deck, alpha=0.5).best_move(later)
        assert len(kept.memo) == size


def test_search_credits_the_next_captures_where_it_stops() -> None:
    # One move deep: we play 2, which captures nothing. On {2, 4, 6} our 10
    # could then take 4 + 6, and the opponent's 8 could take 2 + 6
    state = search.from_hands({4, 6}, {2, 10}, {8, 1})
    searcher = search.Search(make_deck(20), alpha=0.5, depth=1, exhaustive=0, leaf=0.5)
    _, values = searcher.best_move(state, [2])
    assert values == {2: (0.5 * (10 + 8 + 6), 0.5 * (16 - 4 + 6))}


def test_endgame_averages_over_the_hidden_hands() -> None:
    # 8 cards, 3 each, 2 discarded: the opponent holds 3 of the 5 unseen
    # cards, so it may hold 10 hands
    status = make_status(8, {2, 5, 8})
    total = dict.fromkeys(status.hand, 0.0)
    for theirs in itertools.combinations([1, 3, 4, 6, 7], 3):
        fresh = search.Search(status.deck, alpha=player.SEARCH_ALPHA)
        _, values = fresh.best_move(search.from_hands(set(), status.hand, set(theirs)))
        for card, scores in values.items():
            total[card] += fresh.utility(scores, search.US)
    owl = player.Player()
    owl.game_start(status)
    assert owl.play(status) == max(total, key=lambda c: (total[c], -c))


def test_a_prime_that_captures_nothing_is_worth_a_bonus() -> None:
    owl = player.Player()
    status = make_status(20, {9, 13, 17}, [5, 8], {5, 8})
    knowledge = tracker.analyze(status)
    # 13 captures 5 + 8, 17 captures nothing, and 9 is not a prime
    assert [owl.prime_bonus(status, knowledge, c) for c in (9, 13, 17)] == [0, 0, player.PRIME_WEIGHT * 17]


def greedy_game(rng: random.Random, greedy: bool) -> tuple[set[int], set[int], list[int], set[int]]:
    """8 moves each of a 40-card game against a greedy or a random opponent."""
    deck = make_deck(40)
    cards = rng.sample(range(1, 41), 30)
    ours, theirs = set(cards[:15]), set(cards[15:])
    table: frozenset[int] = frozenset()
    history = []
    for turn in range(16):
        if turn % 2 == 0:
            card = rng.choice(sorted(ours))
        elif greedy:
            card = max(theirs, key=lambda c: (rules.gain(deck, table, c), -c))
        else:
            card = rng.choice(sorted(theirs))
        (theirs if turn % 2 else ours).remove(card)
        history.append(card)
        table = rules.table_after(table, card)
    return ours, theirs, history, set(table)


def test_a_greedy_opponent_is_recognized() -> None:
    rng = random.Random(5)
    for _ in range(50):
        ours, theirs, history, table = greedy_game(rng, greedy=True)
        k = tracker.analyze(make_status(40, ours, history, table), 3.0, 4)
        assert k.opponent_greedy
        # No card of its hand is ruled out
        assert theirs <= k.unseen
        assert not tracker.analyze(make_status(40, ours, history, table), 3.0, 9).opponent_greedy
    wrong = 0
    for _ in range(50):
        ours, _, history, table = greedy_game(rng, greedy=False)
        wrong += tracker.analyze(make_status(40, ours, history, table), 3.0, 4).opponent_greedy
    assert wrong == 0


def test_the_search_expects_the_reply_of_a_greedy_opponent() -> None:
    # Our 1 captures nothing on {4, 6}. The 10 of the opponent then captures
    # 4 + 6, for 24 points, and its 15 captures nothing
    searcher = search.Search(make_deck(20), alpha=0.5, depth=2, exhaustive=0)
    searcher.greedy = True
    _, values = searcher.best_move(search.from_hands({4, 6}, {1, 2}, {10, 15}), [1])
    assert values == {1: (0, 8 + 6 + 10)}


# --- Time --------------------------------------------------------------------


def test_no_time_left_plays_the_look_ahead(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(player, "SEARCH_TIME", -1.0)
    owl = player.Player()
    status = make_status(10, {1, 4, 6, 8, 9})
    owl.game_start(status)
    knowledge = tracker.analyze(status)
    with pytest.raises(search.Timeout):
        owl.searcher.deadline = 0.0
        owl.endgame(status, knowledge)
    assert owl.play(status) == owl.look_ahead(status, knowledge)


def test_a_timeout_keeps_the_hands_already_searched(monkeypatch: pytest.MonkeyPatch) -> None:
    # The time is up on the third hand: the values are the average of two
    owl = player.Player()
    status = make_status(12, {1, 4, 6, 8, 9})
    owl.game_start(status)
    hands = [[2, 3, 5, 7, 10], [2, 3, 5, 7, 11], [2, 3, 5, 7, 12]]
    cards = sorted(status.hand)
    expected = owl.search_hands(status, hands[:2], cards)
    search_one = owl.searcher.best_move

    def best_move(root: search.State, cards: list[int]) -> tuple:
        if 12 in root.hands[search.THEM]:
            raise search.Timeout
        return search_one(root, cards)

    monkeypatch.setattr(owl.searcher, "best_move", best_move)
    assert owl.search_hands(status, hands, cards) == expected


def test_game_start_turns_off_the_garbage_collector() -> None:
    gc.enable()
    try:
        player.Player().game_start(make_status(10, {1, 4, 6, 8, 9}))
        assert not gc.isenabled()
    finally:
        gc.enable()


# --- Safety: no forfeits -----------------------------------------------------


def play_game(size: int, each: int, seed: int) -> float:
    """A game against a random player; returns the time of our slowest move."""
    rng = random.Random(seed)
    cards = rng.sample(range(1, size + 1), 2 * each)
    ours, theirs = set(cards[:each]), set(cards[each:])
    table: set[int] = set()
    history: list[int] = []
    slowest = 0.0
    owl = player.Player()
    owl.game_start(make_status(size, ours))
    for turn in range(2 * each):
        hand = ours if turn % 2 == 0 else theirs
        if hand is ours:
            status = make_status(size, ours, history, table)
            start = time.perf_counter()
            card = owl.play(status)
            slowest = max(slowest, time.perf_counter() - start)
            assert type(card) is int and card in ours
        else:
            card = rng.choice(sorted(theirs))
        hand.remove(card)
        history.append(card)
        captured = sweepstone.determine_capture(table, card)
        table = table - captured if captured else table | {card}
    return slowest


@pytest.mark.parametrize("size, each", [(10, 5), (11, 3), (100, 50), (100, 25)])
def test_every_move_is_legal_and_in_time(size: int, each: int) -> None:
    # The limit is 2 s, on a machine that may be slower than ours
    assert play_game(size, each, seed=1) < 1.5


def test_every_move_is_legal_when_the_time_runs_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(player, "SEARCH_TIME", 0.002)
    for seed in range(3):
        play_game(60, 20, seed)


def broken(*args) -> None:
    raise MemoryError


def test_an_error_in_the_engine_plays_the_best_capture(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setattr(tracker, "analyze", broken)
    # On {4, 12}, 16 takes both cards; 1 and 5 take nothing
    assert player.Player().play(make_status(20, {1, 5, 16}, [4, 12], {4, 12})) == 16
    # The error is not hidden: it is printed
    assert "MemoryError" in capsys.readouterr().err


def test_an_illegal_card_of_the_engine_is_not_played(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(player.Player, "choose", lambda self, status: 99)
    play_game(30, 10, seed=3)


def test_the_smallest_card_when_everything_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tracker, "analyze", broken)
    monkeypatch.setattr(sweepstone, "determine_capture", broken)
    assert player.Player().play(make_status(20, {3, 5, 16}, [4, 12], {4, 12})) == 3
