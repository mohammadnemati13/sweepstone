"""A local arena: plays Midnight Owl against other players, fast.

`sweepstone-cup.py qualify` plays only 5 deals, too few to tell two versions
of the player apart. The arena plays in a single process, with the official
rules, on as many random deals as asked, of the sizes of the competition
(10 to 100 cards, 0 to 50% discarded). On each deal each player moves first
once, a new `Player` object plays each deal, and an exception or an illegal
card forfeits the game. The deals depend only on the seed.

A player is a `player.py` file, or one of the reference opponents defined
here: `random`, `greedy` (the strategy of Greedor), `cautious` (it only
defends), `greedor` (Greedor the Collector itself), and `oracle` (the
Oracle of Phantom Hands, the stronger example of the course, which thinks
for 0.75 s on each move: 40 deals take about 10 minutes with 4 jobs).
`--details` splits the points by size of the deck and by quarter of the
game, to see where they are won or lost. `--set` changes a constant of the
player for one run, to tune the weights without editing `player.py`.

Run from `project-work`:

    uv run python submissions/mohammadnemati13/tools/arena.py --jobs 4
    uv run python submissions/mohammadnemati13/tools/arena.py cautious --deals 500 --jobs 4
    uv run python submissions/mohammadnemati13/tools/arena.py --benchmark --jobs 4
    uv run python submissions/mohammadnemati13/tools/arena.py oracle --deals 40 --jobs 4 --details
    uv run python submissions/mohammadnemati13/tools/arena.py cautious --jobs 4 --set RISK_WEIGHT=0.7
"""

import argparse
import gc
import importlib.util
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
PROJECT_WORK = HERE.parents[3]
OWL = str(HERE.parents[1] / "player.py")
GREEDOR = str(PROJECT_WORK / "submissions" / "avid-accumulator" / "player.py")
ORACLE = str(PROJECT_WORK / "submissions" / "anthropic-claude" / "player.py")
sys.path.insert(0, str(PROJECT_WORK))

import sweepstone  # noqa: E402

# A move longer than this, in seconds, is counted as slow
SLOW_MOVE = 0.5


# --- The reference opponents -------------------------------------------------


class RandomPlayer(sweepstone.Player):
    """Plays a random card (seeded, so that the arena repeats)."""

    NAME = "Reference Random"

    def __init__(self) -> None:
        super().__init__()
        self.rng = random.Random(0)

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def play(self, status: sweepstone.Status) -> int:
        return self.rng.choice(sorted(status.hand))


def points(status: sweepstone.Status, table: set[int], card: int) -> int:
    return sum(status.deck[c] for c in sweepstone.determine_capture(table, card))


class GreedyPlayer(sweepstone.Player):
    """The best capture now; on a tie, the smallest card (like Greedor)."""

    NAME = "Reference Greedy"

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def play(self, status: sweepstone.Status) -> int:
        return max(status.hand, key=lambda c: (points(status, status.table, c), -c))


class CautiousPlayer(sweepstone.Player):
    """Leaves the opponent the smallest best capture; then the best capture now."""

    NAME = "Reference Cautious"

    def game_start(self, status: sweepstone.Status) -> None:
        pass

    def play(self, status: sweepstone.Status) -> int:
        unseen = set(status.deck) - status.hand - set(status.history)

        def key(card: int) -> tuple[int, int, int]:
            taken = sweepstone.determine_capture(status.table, card)
            after = status.table - taken if taken else status.table | {card}
            danger = max((points(status, after, c) for c in unseen), default=0)
            return (-danger, points(status, status.table, card), -card)

        return max(status.hand, key=key)


REFERENCES = {"random": RandomPlayer, "greedy": GreedyPlayer, "cautious": CautiousPlayer}


def load_player(name: str) -> type[sweepstone.Player]:
    """A reference opponent by name, or the class `Player` of a player.py file."""
    if name in REFERENCES:
        return REFERENCES[name]
    path = str(Path({"greedor": GREEDOR, "oracle": ORACLE}.get(name, name)).resolve())
    sys.path.insert(0, str(Path(path).parent))
    spec = importlib.util.spec_from_file_location(f"arena_{abs(hash(path))}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Player


# --- The games ---------------------------------------------------------------


def card_value(card: int) -> int:
    """The points of a card, as in docs/rules.md (1 is not a power of two)."""
    value = card
    if card > 1 and card & (card - 1) == 0:
        value *= 2
    if card > 1 and all(card % d for d in range(2, int(card**0.5) + 1)):
        value = -value
    return value


def random_deal(rng: random.Random, no_discards: bool) -> tuple[int, tuple[set[int], set[int]]]:
    """A random deal: the number of cards, and the two hands."""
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
    return num_cards, (set(cards[:each]), set(cards[each : 2 * each]))


@dataclass
class Stats:
    """The results of one player."""

    points: int = 0
    wins: int = 0
    forfeits: int = 0
    max_move: float = 0.0
    # Moves longer than SLOW_MOVE
    slow_moves: int = 0
    # The points by size of the deck, and by quarter of the game
    by_size: dict[str, int] = field(default_factory=dict)
    by_quarter: list[int] = field(default_factory=lambda: [0, 0, 0, 0])

    def add(self, other: "Stats") -> None:
        self.points += other.points
        self.wins += other.wins
        self.forfeits += other.forfeits
        self.max_move = max(self.max_move, other.max_move)
        self.slow_moves += other.slow_moves
        for size, points in other.by_size.items():
            self.by_size[size] = self.by_size.get(size, 0) + points
        self.by_quarter = [a + b for a, b in zip(self.by_quarter, other.by_quarter)]


def size_class(num_cards: int) -> str:
    """The class of a deck by its number of cards: 10-39, 40-69, 70-100."""
    return "10-39" if num_cards < 40 else "40-69" if num_cards < 70 else "70-100"


def play_game(players: list, num_cards: int, hands: tuple, first: int, stats: list[Stats]) -> list[int]:
    """Plays one game; `first` moves first. Returns the scores of both players."""
    deck = {c: card_value(c) for c in range(1, num_cards + 1)}
    order = [first, 1 - first]
    hand = {order[0]: set(hands[0]), order[1]: set(hands[1])}
    captured: dict[int, set[int]] = {0: set(), 1: set()}
    table: set[int] = set()
    history: list[int] = []

    def status(p: int) -> sweepstone.Status:
        return sweepstone.Status(set(table), set(hand[p]), list(history), set(captured[p]), dict(deck), None, None, None)

    for p in (0, 1):
        players[p].game_start(status(p))
    turns = 2 * len(hands[0])
    for turn in range(turns):
        p = order[turn % 2]
        start = time.perf_counter()
        try:
            card = players[p].play(status(p))
        except Exception as error:  # noqa: BLE001 - any exception forfeits
            print(f"FORFEIT {players[p].NAME}: {type(error).__name__}: {error}")
            stats[p].forfeits += 1
            return [0, 0]
        elapsed = time.perf_counter() - start
        stats[p].max_move = max(stats[p].max_move, elapsed)
        stats[p].slow_moves += elapsed > SLOW_MOVE
        if card not in hand[p]:
            print(f"FORFEIT {players[p].NAME}: illegal card {card!r}")
            stats[p].forfeits += 1
            return [0, 0]
        hand[p].remove(card)
        history.append(card)
        taken = sweepstone.determine_capture(table, card)
        if taken:
            table -= taken
            captured[p] |= taken
            stats[p].by_quarter[4 * turn // turns] += sum(deck[c] for c in taken)
        else:
            table.add(card)
    scores = [sum(deck[c] for c in captured[p]) for p in (0, 1)]
    for p in (0, 1):
        size = size_class(num_cards)
        stats[p].by_size[size] = stats[p].by_size.get(size, 0) + scores[p]
    return scores


def change_constants(cls: type[sweepstone.Player], changes: list[str]) -> None:
    """Sets constants of the file of a player: `NAME=VALUE`, with a number."""
    constants = cls.play.__globals__
    for change in changes:
        name, _, value = change.partition("=")
        if name not in constants:
            raise SystemExit(f"{cls.NAME} has no constant {name}")
        constants[name] = float(value) if "." in value else int(value)


def play_deals(
    names: list[str], seed: int, first_deal: int, count: int, no_discards: bool, changes: list[str]
) -> list[Stats]:
    """Plays deals `first_deal` to `first_deal + count - 1`, both orders each."""
    classes = [load_player(name) for name in names]
    change_constants(classes[0], changes)
    stats = [Stats(), Stats()]
    for number in range(first_deal, first_deal + count):
        num_cards, hands = random_deal(random.Random(f"{seed}-{number}"), no_discards)
        # A new Player object for each deal, as a new match in the competition
        players = [cls() for cls in classes]
        for first in (0, 1):
            scores = play_game(players, num_cards, hands, first, stats)
            stats[0].points += scores[0]
            stats[1].points += scores[1]
            if scores[0] != scores[1]:
                stats[0 if scores[0] > scores[1] else 1].wins += 1
        # In the competition each player has its own process. Here they share
        # one, and Midnight Owl turns off the garbage collector, so the cycles
        # made by the other player (and by sweepstone.determine_capture) are
        # collected every 10 deals, out of the timed moves
        if number % 10 == 9:
            gc.collect()
    return stats


def match(names: list[str], deals: int, seed: int, jobs: int, no_discards: bool, changes: list[str]) -> list[Stats]:
    """Plays `deals` deals between two players, split among `jobs` processes."""
    chunk = -(-deals // jobs)
    ranges = [(i, min(chunk, deals - i)) for i in range(0, deals, chunk)]
    with ProcessPoolExecutor(jobs) as pool:
        games = [pool.submit(play_deals, names, seed, i, n, no_discards, changes) for i, n in ranges]
        parts = [game.result() for game in games]
    total = [Stats(), Stats()]
    for part in parts:
        total[0].add(part[0])
        total[1].add(part[1])
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("opponent", nargs="?", default="greedor", help="a player.py, or random, greedy, cautious, greedor, oracle")
    parser.add_argument("--player", default=OWL, help="the player to test (default: Midnight Owl)")
    parser.add_argument("--deals", type=int, default=200, help="random deals (default: 200)")
    parser.add_argument("--seed", type=int, default=2026, help="the seed of the deals (default: 2026)")
    parser.add_argument("--jobs", type=int, default=1, help="processes in parallel (default: 1)")
    parser.add_argument("--no-discards", action="store_true", help="deal every card: the opponent's hand is known")
    parser.add_argument("--benchmark", action="store_true", help="play against every reference opponent and Greedor")
    parser.add_argument("--details", action="store_true", help="the points by size of the deck and quarter of the game")
    parser.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="change a constant of the player")
    args = parser.parse_args()
    change_constants(load_player(args.player), args.set)  # a wrong name stops here

    opponents = ["random", "greedy", "cautious", "greedor"] if args.benchmark else [args.opponent]
    name = load_player(args.player).NAME
    print(f"{name}, {args.deals} deals per opponent, seed {args.seed}" + "".join(f", {change}" for change in args.set))
    print(f"{'opponent':<24}{'points':>10}{'opp. pts':>10}{'ratio':>8}{'wins':>7}{'losses':>8}{'forfeits':>10}{'max move':>11}{'slow':>6}")
    for opponent in opponents:
        start = time.perf_counter()
        ours, theirs = match([args.player, opponent], args.deals, args.seed, args.jobs, args.no_discards, args.set)
        ratio = f"{ours.points / theirs.points:.3f}" if theirs.points > 0 else "-"
        print(
            f"{load_player(opponent).NAME:<24}{ours.points:>10}{theirs.points:>10}{ratio:>8}{ours.wins:>7}"
            f"{theirs.wins:>8}{ours.forfeits:>10}{ours.max_move * 1000:>9.0f}ms{ours.slow_moves:>6}   ({time.perf_counter() - start:.0f} s)"
        )
        if args.details:
            for size in ("10-39", "40-69", "70-100"):
                a, b = ours.by_size.get(size, 0), theirs.by_size.get(size, 0)
                print(f"  {size + ' cards':<22}{a:>10}{b:>10}{a - b:>+10}")
            for quarter in range(4):
                a, b = ours.by_quarter[quarter], theirs.by_quarter[quarter]
                print(f"  {'quarter ' + str(quarter + 1):<22}{a:>10}{b:>10}{a - b:>+10}")


if __name__ == "__main__":
    main()
