"""Plays Midnight Owl against every reference opponent, and Greedor.

The reference opponents are in `tools/opponents/`: a random player, a
greedy one (the strategy of Greedor the Collector), and a cautious one that
only defends. Each is played on the same random deals, so that the table
shows where the player gains, and a new version can be compared with the
numbers of the old one.

Run from `project-work`:

    uv run python submissions/mohammadnemati13/tools/benchmark.py
    uv run python submissions/mohammadnemati13/tools/benchmark.py --deals 500 --jobs 4 --csv benchmark.csv
"""

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))

import arena  # noqa: E402

OPPONENTS = [
    HERE.parent / "opponents" / "random_player.py",
    HERE.parent / "opponents" / "greedy.py",
    HERE.parent / "opponents" / "cautious.py",
    arena.PROJECT_WORK / "submissions" / "avid-accumulator" / "player.py",
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("player", nargs="?", default=arena.DEFAULT_PLAYERS[0], help="the player.py to test")
    parser.add_argument("--deals", type=int, default=200, help="random deals for each opponent (default: 200)")
    parser.add_argument("--seed", type=int, default=2026, help="the seed of the deals (default: 2026)")
    parser.add_argument("--jobs", type=int, default=1, help="processes in parallel (default: 1)")
    parser.add_argument("--no-discards", action="store_true", help="deal every card: the opponent's hand is known")
    parser.add_argument("--csv", metavar="FILE", help="write the table to FILE")
    args = parser.parse_args()

    name = arena.load_player(args.player).NAME
    rows = []
    for opponent in OPPONENTS:
        paths = [args.player, str(opponent)]
        chunk = -(-args.deals // args.jobs)
        ranges = [(i, min(chunk, args.deals - i)) for i in range(0, args.deals, chunk)]
        with ProcessPoolExecutor(args.jobs) as pool:
            parts = [f.result() for f in [pool.submit(arena.play_deals, paths, args.seed, i, n, args.no_discards) for i, n in ranges]]
        ours, theirs = arena.merge([p[0] for p in parts])
        games = sum(len(p[1]) for p in parts)
        ratio = ours.points / theirs.points if theirs.points > 0 else float("inf")
        rows.append([arena.load_player(str(opponent)).NAME, games, ours.points, theirs.points,
                     f"{ratio:.3f}", ours.wins, theirs.wins, ours.forfeits, f"{ours.max_move * 1000:.1f}"])

    header = ["opponent", "games", "points", "opp. points", "ratio", "wins", "losses", "forfeits", "max move ms"]
    print(f"{name}, {args.deals} deals per opponent, seed {args.seed}")
    print(f"{header[0]:<24}" + "".join(f"{h:>12}" for h in header[1:]))
    for row in rows:
        print(f"{row[0]:<24}" + "".join(f"{v:>12}" for v in row[1:]))
    if args.csv:
        with open(args.csv, "w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            writer.writerows(rows)
        print(f"written to {args.csv}")


if __name__ == "__main__":
    main()
