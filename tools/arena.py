"""A local arena: plays two players against each other, fast.

`sweepstone-cup.py qualify` plays only 5 deals, and each new version of the
player plays them all again in new processes: too few deals to tell two
versions apart, and too slow to try many ideas. The arena plays the games
in this process, with the official rules, on as many random deals as asked,
of every size of the competition (10 to 100 cards, 0 to 50% discarded).
As in the competition, on each deal each player moves first once, and a new
`Player` object plays each deal.

Run from `project-work`, for example:

    uv run python submissions/mohammadnemati13/tools/arena.py
    uv run python submissions/mohammadnemati13/tools/arena.py --deals 500 --jobs 4
    uv run python submissions/mohammadnemati13/tools/arena.py \\
        submissions/mohammadnemati13/player.py submissions/anarchic-ape/player.py
    uv run python submissions/mohammadnemati13/tools/arena.py --by-size --csv games.csv

With `--by-size`, the results are also split by the size of the deal; with
`--csv`, every game is written to a CSV file, one row each.

Two players that import modules with the same name (two versions of Midnight
Owl, both importing `owl`) can't be compared in the same process: copy the
old version, with its modules renamed, or compare each against the same
reference player.
"""

import argparse
import csv
import importlib.util
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
PROJECT_WORK = HERE.parents[3]
sys.path.insert(0, str(PROJECT_WORK))

import sweepstone  # noqa: E402

# The players by default: Midnight Owl against Greedor the Collector
DEFAULT_PLAYERS = [
    str(HERE.parents[1] / "player.py"),
    str(PROJECT_WORK / "submissions" / "avid-accumulator" / "player.py"),
]
MOVE_LIMIT = 2.0  # seconds, as in the competition


def card_value(card: int) -> int:
    """The points of a card, as in docs/rules.md (1 is not a power of two)."""
    value = card
    if card > 1 and card & (card - 1) == 0:
        value *= 2
    if card > 1 and all(card % d for d in range(2, int(card**0.5) + 1)):
        value = -value
    return value


def load_player(path: str) -> type[sweepstone.Player]:
    """Loads the class `Player` of `path`, as the framework does."""
    directory = str(Path(path).resolve().parent)
    if directory not in sys.path:
        sys.path.insert(0, directory)
    name = f"arena_player_{abs(hash(path))}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Player


@dataclass
class Deal:
    number: int
    num_cards: int
    discarded: int
    hands: tuple[frozenset[int], frozenset[int]]


def random_deal(rng: random.Random, number: int, no_discards: bool = False) -> Deal:
    """A random deal of the sizes of the competition."""
    num_cards = rng.randint(10, 100)
    discarded = 0 if no_discards else rng.randint(0, num_cards // 2)
    if no_discards and num_cards % 2:
        num_cards -= 1  # an even deck, all of it dealt
    # Both players get the same number of cards
    if (num_cards - discarded) % 2:
        discarded += 1 if discarded < num_cards // 2 else -1
    cards = list(range(1, num_cards + 1))
    rng.shuffle(cards)
    each = (num_cards - discarded) // 2
    hands = (frozenset(cards[:each]), frozenset(cards[each : 2 * each]))
    assert len(hands[0]) == len(hands[1]) > 0
    return Deal(number, num_cards, discarded, hands)


@dataclass
class Game:
    """One game, as a row of the CSV file."""

    deal: int
    num_cards: int
    discarded: int
    first: int  # the index of the player that moved first
    score0: int
    score1: int
    forfeit: int | None  # the index of the player that forfeited, if any


# The sizes of the deals in the report of --by-size: (label, smallest, largest)
SIZES = [("10-30 cards", 10, 30), ("31-60 cards", 31, 60), ("61-100 cards", 61, 100)]
DISCARDS = [("0-15% discarded", 0.0, 0.15), ("15-35% discarded", 0.15, 0.35), ("35-50% discarded", 0.35, 0.51)]


@dataclass
class Stats:
    """The results of one player."""

    points: int = 0
    wins: int = 0
    forfeits: int = 0
    max_move: float = 0.0
    moves: int = 0
    move_time: float = 0.0
    errors: list[str] = field(default_factory=list)


def play_game(players: list[sweepstone.Player], deal: Deal, first: int, stats: list[Stats]) -> tuple[list[int], int | None]:
    """Plays one game; `first` is the index of the player that moves first.

    Returns the scores, in the order of `players`, and the index of the
    player that forfeited, if any. A player that raises an exception or plays
    an illegal card forfeits: the game stops, and nobody scores.
    """
    deck = {c: card_value(c) for c in range(1, deal.num_cards + 1)}
    order = [first, 1 - first]
    hands = {order[0]: set(deal.hands[0]), order[1]: set(deal.hands[1])}
    captured: dict[int, set[int]] = {0: set(), 1: set()}
    table: set[int] = set()
    history: list[int] = []

    def status(p: int) -> sweepstone.Status:
        return sweepstone.Status(set(table), set(hands[p]), list(history), set(captured[p]), dict(deck), None, None, None)

    for p in (0, 1):
        players[p].game_start(status(p))
    for turn in range(2 * len(deal.hands[0])):
        p = order[turn % 2]
        start = time.perf_counter()
        try:
            card = players[p].play(status(p))
        except Exception as error:  # noqa: BLE001 - any exception forfeits
            stats[p].forfeits += 1
            stats[p].errors.append(f"{type(error).__name__}: {error}")
            return [0, 0], p
        elapsed = time.perf_counter() - start
        stats[p].moves += 1
        stats[p].move_time += elapsed
        stats[p].max_move = max(stats[p].max_move, elapsed)
        if card not in hands[p]:
            stats[p].forfeits += 1
            stats[p].errors.append(f"illegal card {card!r}")
            return [0, 0], p
        hands[p].remove(card)
        history.append(card)
        taken = sweepstone.determine_capture(table, card)
        if taken:
            table -= taken
            captured[p] |= taken
        else:
            table.add(card)
    return [sum(deck[c] for c in captured[p]) for p in (0, 1)], None


def play_deals(paths: list[str], seed: int, first_deal: int, count: int, no_discards: bool = False) -> tuple[list[Stats], list[Game]]:
    """Plays deals `first_deal` to `first_deal + count - 1`, both orders each."""
    classes = [load_player(path) for path in paths]
    stats = [Stats(), Stats()]
    games = []
    for number in range(first_deal, first_deal + count):
        deal = random_deal(random.Random(f"{seed}-{number}"), number, no_discards)
        # A new Player object for each deal, as a new match in the competition
        players = [cls() for cls in classes]
        for first in (0, 1):
            scores, forfeit = play_game(players, deal, first, stats)
            stats[0].points += scores[0]
            stats[1].points += scores[1]
            if scores[0] != scores[1]:
                stats[0 if scores[0] > scores[1] else 1].wins += 1
            games.append(Game(number, deal.num_cards, deal.discarded, first, scores[0], scores[1], forfeit))
    return stats, games


def merge(parts: list[list[Stats]]) -> list[Stats]:
    total = [Stats(), Stats()]
    for part in parts:
        for t, s in zip(total, part):
            t.points += s.points
            t.wins += s.wins
            t.forfeits += s.forfeits
            t.moves += s.moves
            t.move_time += s.move_time
            t.max_move = max(t.max_move, s.max_move)
            t.errors += s.errors
    return total


def report_by_size(names: list[str], games: list[Game]) -> None:
    """Prints the points of both players for each size of deal."""
    print()
    print(f"{'deals':<20}{'games':>7}{names[0][:20]:>22}{names[1][:20]:>22}{'ratio':>8}")
    groups = [(label, lambda g, lo=lo, hi=hi: lo <= g.num_cards <= hi) for label, lo, hi in SIZES]
    groups += [(label, lambda g, lo=lo, hi=hi: lo <= g.discarded / g.num_cards < hi) for label, lo, hi in DISCARDS]
    for label, belongs in groups:
        chosen = [g for g in games if belongs(g)]
        a = sum(g.score0 for g in chosen)
        b = sum(g.score1 for g in chosen)
        ratio = f"{a / b:.3f}" if b > 0 else "-"
        print(f"{label:<20}{len(chosen):>7}{a:>22}{b:>22}{ratio:>8}")


def write_csv(path: str, names: list[str], games: list[Game]) -> None:
    """Writes every game to `path`, one row each."""
    with open(path, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["deal", "num_cards", "discarded", "first", "player0", "player1", "score0", "score1", "forfeit"])
        for g in games:
            first = names[g.first]
            forfeit = "" if g.forfeit is None else names[g.forfeit]
            writer.writerow([g.deal, g.num_cards, g.discarded, first, names[0], names[1], g.score0, g.score1, forfeit])
    print(f"{len(games)} games written to {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("players", nargs="*", default=DEFAULT_PLAYERS, help="two player.py files")
    parser.add_argument("--deals", type=int, default=100, help="the number of random deals (default: 100)")
    parser.add_argument("--seed", type=int, default=2026, help="the seed of the deals (default: 2026)")
    parser.add_argument("--jobs", type=int, default=1, help="processes in parallel (default: 1)")
    parser.add_argument("--no-discards", action="store_true", help="deal every card: the opponent's hand is known")
    parser.add_argument("--by-size", action="store_true", help="also split the results by the size of the deal")
    parser.add_argument("--csv", metavar="FILE", help="write every game to FILE")
    args = parser.parse_args()
    if len(args.players) != 2:
        parser.error("give two players, or none for Midnight Owl against Greedor")

    names = [load_player(path).NAME for path in args.players]
    start = time.perf_counter()
    chunk = -(-args.deals // args.jobs)
    ranges = [(i, min(chunk, args.deals - i)) for i in range(0, args.deals, chunk)]
    if args.jobs == 1:
        parts = [play_deals(args.players, args.seed, i, n, args.no_discards) for i, n in ranges]
    else:
        with ProcessPoolExecutor(args.jobs) as pool:
            futures = [pool.submit(play_deals, args.players, args.seed, i, n, args.no_discards) for i, n in ranges]
            parts = [f.result() for f in futures]
    stats = merge([p[0] for p in parts])
    games = [g for p in parts for g in p[1]]
    elapsed = time.perf_counter() - start

    print(f"{args.deals} deals, {len(games)} games, seed {args.seed}, {elapsed:.1f} s")
    print(f"{'player':<28}{'points':>10}{'wins':>7}{'forfeits':>10}{'avg move':>11}{'max move':>11}")
    for name, s in zip(names, stats):
        avg = s.move_time / max(1, s.moves)
        print(f"{name:<28}{s.points:>10}{s.wins:>7}{s.forfeits:>10}{avg * 1000:>9.2f}ms{s.max_move * 1000:>9.1f}ms")
    ratio = stats[0].points / stats[1].points if stats[1].points else float("inf")
    print(f"points ratio {names[0]} / {names[1]}: {ratio:.3f}")
    for name, s in zip(names, stats):
        if s.max_move > MOVE_LIMIT / 2:
            print(f"WARNING: {name} took {s.max_move:.2f} s on a move: too close to the limit of {MOVE_LIMIT} s")
        for error in s.errors[:5]:
            print(f"FORFEIT {name}: {error}")
    if args.by_size:
        report_by_size(names, games)
    if args.csv:
        write_csv(args.csv, names, games)


if __name__ == "__main__":
    main()
