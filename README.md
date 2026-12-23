# Midnight Owl

A player for *Sweepstone*, the project work of the Computational Intelligence
course at Politecnico di Torino (2026/27).

- Author: Mohammad Nemati (s360056)
- Entry point: `player.py`, class `Player`

## Strategy

### Greedy capture

For every card in its hand, the player computes the points it would capture
now (the played card included, with the values of `status.deck`).

### Defensive look-ahead

A card that captures nothing stays on the table, and a capture changes the
table too: either way, the opponent plays next on the table we leave. The
cards the opponent may hold are those that are neither in our hand nor
already played. For each of our cards, the player computes the best capture
the opponent could make with any of them on the resulting table (the risk),
and plays the card that maximizes

    gain - RISK_WEIGHT * risk

with `RISK_WEIGHT = 0.5`: the opponent may not hold the dangerous card, so
the worst case counts only half.

Ties are broken by keeping the valuable cards: the player plays the card
that is worth the least itself (primes first, powers of two last), so that
its best cards stay in hand for a later capture.

### Fast rules

`owl/rules.py` reimplements the rules on frozen sets: the capture of a card
(the subset with the fewest cards, then the one with the smallest card), the
table after a move, and the value of each card. Captures are cached with
`functools.lru_cache`, since the look-ahead asks for the same table and card
over and over. `tools/check_rules.py` checks 20,000 random captures against
`sweepstone.determine_capture`: all identical, about 1.4 times faster on a
first query and 5 times faster from the cache. A whole 100-card game of
Midnight Owl against itself went from 0.43 s to 0.27 s, with the same moves.

## Files

| File | Content |
| --- | --- |
| `player.py` | The player, class `Player`. |
| `owl/rules.py` | The rules, reimplemented and cached. |
| `owl/tracker.py` | What the player knows of the hidden cards, rebuilt from the history. |
| `tools/check_rules.py` | Checks `owl/rules.py` against the framework (run from `project-work`). |
| `tools/check_tracker.py` | Checks `owl/tracker.py` against the hidden state of random games. |
| `tools/arena.py` | A local arena: two players on many random deals, fast (run from `project-work`). |
| `tests/` | Unit tests, with pytest. |

## Tests

From `project-work`:

```sh
uv run pytest submissions/mohammadnemati13/tests
```

`tests/test_owl_rules.py` checks the card values (the table of
`docs/rules.md`, and larger cards), the example of the rules, the choice of
the subset with the fewest cards and then with the smallest card, the cases
without a capture, the table after a move, the points captured, and 5,000
random captures against `sweepstone.determine_capture`.

## Results

| Opponent | Midnight Owl | Opponent |
| --- | ---: | ---: |
| Greedor the Collector (qualification, 5 deals) | 672 | 502 |
| Chaos Monkey (same deals) | 1,176 | 124 |

## Card tracking

`owl/tracker.py` rebuilds what the player can know of the hidden cards. The
`Status` gives only our side of the game, but `history` holds every card
played, in order: replaying it from an empty table, with the same rules,
gives every capture of both players. From the parity of `len(history)` the
player knows who moved first, and so which cards the opponent played, how
many it still holds, and its captures and score. The unseen cards, neither
ours nor played, are the opponent's hand plus the discarded cards; when no
card was discarded, the opponent's hand is known exactly.

`tools/check_tracker.py` plays 500 random games and, before each of their
20,840 moves, compares what the tracker deduces with the hidden truth: all
identical. `tests/test_tracker.py` checks small games by hand.

An experiment: with the opponent's hand known exactly (no discards), a
higher risk weight (0.75 or 1.0 instead of 0.5) seemed natural, but over
300 simulated deals against Greedor it did slightly worse (1.600 and 1.594
times Greedor's points, against 1.611), so the weight stays 0.5.

## Local arena

`sweepstone-cup.py qualify` plays only 5 deals: the scores change a lot from
one pool of deals to another (on five other random deals, Midnight Owl beat
Greedor 506 to 446 instead of 986 to 284), so 5 deals can't tell two
versions of the player apart. `tools/arena.py` plays two players against
each other in a single process, with the official rules, on any number of
random deals of the sizes of the competition (10 to 100 cards, 0 to 50%
discarded, the same number of cards to each player). As in the competition,
on each deal each player moves first once, a new `Player` object plays each
deal, and an exception or an illegal card forfeits the game. It reports the
points, the wins, the forfeits, and the average and longest move of each
player; `--jobs` splits the deals among processes. The deals depend only on
`--seed` and their number, so two runs compare the players on the same deals.

From `project-work`:

```sh
uv run python submissions/mohammadnemati13/tools/arena.py --deals 1000 --jobs 4
```

| Players, 1,000 deals (seed 2026) | Points | Wins |
| --- | ---: | ---: |
| Midnight Owl | 568,034 | 1,250 |
| Greedor the Collector | 436,962 | 721 |

Midnight Owl scores 1.30 times Greedor's points. For reference, *Oracle of
Phantom Hands*, the example player of the course that searches with Monte
Carlo sampling, scores 1.66 times Greedor's points on the first 40 of these
deals, with 0.7 s per move: that is the target of the search to come.
