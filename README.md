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

with `RISK_WEIGHT = 1.0`. On a tie, it plays the smallest card: a small card
left on the table makes few sums for the opponent, and the large cards stay
in hand, where they can capture more later.

The first versions broke ties the other way, keeping the valuable cards
(powers of two) in hand and playing the cards worth the least (primes)
first, with `RISK_WEIGHT = 0.5`. The reference opponents of the benchmark
(see below) showed that this was a mistake: a purely defensive player
scored 2.16 times Greedor's points where Midnight Owl scored only 1.27.
On 300 deals against Greedor, the tie-break alone changed everything:

| Tie-break | Points / Greedor's |
| --- | ---: |
| the card worth the least (the first versions) | 1.30 |
| the smallest card | 2.26 |
| the largest card | 0.20 |
| the card worth the most | 0.25 |

With the smallest card, the risk weight matters much less: 2.19 with 0.3,
2.26 with 0.5, 2.33 with 1.0, 2.25 with 2.0.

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
| `owl/expect.py` | The expected best capture of the opponent, over all its possible hands. |
| `owl/state.py` | The state of a game with perfect information, immutable and hashable. |
| `owl/search.py` | A depth-limited max^n search, exhaustive near the end of the game. |
| `owl/sampling.py` | Random hands of the opponent, and the average value of each card over them. |
| `tools/check_rules.py` | Checks `owl/rules.py` against the framework (run from `project-work`). |
| `tools/check_tracker.py` | Checks `owl/tracker.py` against the hidden state of random games. |
| `tools/arena.py` | A local arena: two players on many random deals, fast (run from `project-work`). |
| `tools/benchmark.py` | Midnight Owl against every reference opponent and Greedor, on the same deals. |
| `tools/opponents/` | The reference opponents: random, greedy, cautious. |
| `tests/` | Unit tests, with pytest. |

## Tests

From `project-work`:

    uv run pytest submissions/mohammadnemati13/tests

`tests/test_owl_rules.py` checks the card values (the table of
`docs/rules.md`, and larger cards), the example of the rules, the choice of
the subset with the fewest cards and then with the smallest card, the cases
without a capture, the table after a move, the points captured, and 5,000
random captures against `sweepstone.determine_capture`.

## Results

| Opponent | Midnight Owl | Opponent |
| --- | ---: | ---: |
| Greedor the Collector (qualification, 5 deals) | 452 | 310 |

The 5 qualifying deals are too few to compare versions: see the arena and
the benchmark below.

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
times Greedor's points, against 1.611), so the weight stayed 0.5 (until the tie-break changed: see above).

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

    uv run python submissions/mohammadnemati13/tools/arena.py --deals 1000 --jobs 4

| Players, 1,000 deals (seed 2026) | Points | Wins |
| --- | ---: | ---: |
| Midnight Owl | 568,034 | 1,250 |
| Greedor the Collector | 436,962 | 721 |

With the first tie-break, Midnight Owl scored 1.30 times Greedor's points
(568,034 to 436,962). For reference, *Oracle of Phantom Hands*, the example
player of the course that searches with Monte Carlo sampling, scores 1.66
times Greedor's points on the first 40 of these deals, with 0.7 s per move.

With `--by-size` the arena splits the results by the number of cards and
by the share of discarded cards, and with `--csv FILE` it writes every game
to a CSV file.

## Benchmark

`tools/opponents/` holds three reference opponents, written to measure the
player: *Reference Random* plays a random card; *Reference Greedy* plays the
best capture now, like Greedor; *Reference Cautious* only defends, playing
the card that leaves the opponent the smallest best capture.
`tools/benchmark.py` plays Midnight Owl against each of them and Greedor, on
the same deals. From `project-work`:

    uv run python submissions/mohammadnemati13/tools/benchmark.py --jobs 4

200 deals per opponent (seed 2026), 400 games each:

| Opponent | Midnight Owl | Opponent | Ratio | Wins | Losses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reference Random | 206,484 | 14,650 | 14.09 | 370 | 26 |
| Reference Greedy | 117,800 | 50,576 | 2.33 | 313 | 83 |
| Reference Cautious | 62,470 | 61,552 | 1.01 | 203 | 192 |
| Greedor the Collector | 117,800 | 50,576 | 2.33 | 313 | 83 |

On 1,000 deals against Greedor, Midnight Owl now scores 2.29 times its
points (572,492 to 250,392, 1,568 wins and 406 losses). The cautious player
is the hardest: against a player that never leaves a good capture, the
one-move look-ahead is barely ahead, and a deeper search is needed.

Against *Oracle of Phantom Hands* directly, on the first 40 deals, Midnight
Owl still loses: 26,480 points to 35,520 (0.745), 21 wins and 59 losses,
with 2 ms per move against Oracle's 0.7 s. There is a lot of time left for
a search.

## Expected reply and next move

The ranking of the competition counts the points of each player, not its
wins and not the opponent's points: the opponent's points only matter
through the other players' totals. So the player should above all score.
Two changes to the one-move look-ahead:

**The expected reply.** The risk was the best capture of any unseen card,
as if the opponent held all of them. It holds `opponent_hand_size` of them,
and with no other information every hand is equally likely.
`owl/expect.py` computes the expected best capture over all those hands,
exactly: with the captures sorted from the best, `v[0] >= v[1] >= ...`, the
best of a hand of `k` among `n` cards is `v[i]` with probability
`C(n - 1 - i, k - 1) / C(n, k)`. `tests/test_expect.py` checks it against
every hand of small cases.

**Our next move.** For each card, the player also looks at the best capture
that the cards it keeps could make on the table it leaves, if the opponent
leaves it alone. A card that captures nothing now can still prepare a large
capture: this term separates cards that were tied before.

The value of a card is now

    gain - 0.5 * expected reply + 0.2 * max(0, best next capture)

On 300 deals per opponent, the points of Midnight Owl (seed 2026):

| Version | vs Greedy | vs Cautious |
| --- | ---: | ---: |
| worst case reply, weight 1.0 (before) | 166,386 | 90,104 |
| expected reply, weight 0.5 | 171,554 | 96,060 |
| expected reply 0.5, next move 0.1 | 243,392 | 185,896 |
| **expected reply 0.5, next move 0.2** | **251,668** | **196,098** |
| expected reply 0.5, next move 0.4 | 252,770 | 196,722 |
| expected reply 0.5, next move 1.0 | 212,534 | 154,656 |

The expected reply alone adds about 4% to our points. The next move nearly
doubles the points against the cautious player. Above 0.2, our points stop
growing and the opponent's grow fast (at 0.4 the ratio against Greedy falls
from 2.09 to 1.92), so the weight is 0.2.

Results of this version:

| Test | Midnight Owl | Opponent | Ratio |
| --- | ---: | ---: | ---: |
| Greedor, 1,000 deals | 876,646 | 426,192 | 2.06 |
| Reference Cautious, 200 deals | 138,802 | 91,540 | 1.52 |
| Oracle of Phantom Hands, 40 deals | 38,098 | 40,392 | 0.94 |

Against Greedor our points grew from 572,492 to 876,646 (+53%), and against
Oracle from 26,480 to 38,098, with about 5 ms per move.

## Search with perfect information

`owl/state.py` is the state of a game seen from above: the table, both
hands, the points of both sides from now on, and who moves. It is immutable
and hashable, so that a search can memoize the positions it has seen.
`owl/search.py` searches such games with max^n: Sweepstone is not zero-sum,
so instead of minimax each side picks the move that maximizes its own points
minus `alpha` times the other side's. Away from the end, the search is
limited to `depth` plies and to the `width` most promising moves at the
inner nodes (ordered by the points they capture; a card that captures
nothing is penalized by half its value). When few cards are left, it goes to
the end of the game, with no pruning. A deadline stops it, and the player
then falls back on the one-move look-ahead. `tests/test_search.py` checks
the moves of a state, and the exhaustive search against a plain max^n on 40
random endgames of 8 cards.

The opponent's hand is known only when no card was discarded. The arena and
the benchmark take `--no-discards` to play only such deals. On 100 of them
per opponent (seed 2026), the points of Midnight Owl:

| Version | vs Greedy | vs Cautious | Longest move |
| --- | ---: | ---: | ---: |
| one-move look-ahead only (before) | 125,114 | 99,560 | 0.5 s |
| search, 2 plies, width 5, leaves scored by points only | 86,284 | 47,424 | 0.3 s |
| search, 4 plies, width 5, leaves scored by points only | 111,912 | 87,884 | 0.9 s |
| look-ahead, then exhaustive search of the last 8 cards | 126,056 | 100,252 | 0.5 s |
| **look-ahead, then exhaustive search of the last 10 cards (alpha 0.5)** | **126,542** | **100,750** | 0.5 s |
| look-ahead, then exhaustive search of the last 12 cards | 126,508 | 100,986 | 1.2 s |

A shallow search that scores its leaves only by the points captured is much
worse than the look-ahead: it sees nothing beyond its horizon, while the
look-ahead weighs the opponent's reply and our next capture. The exhaustive
search of the end of the game is exact, but it adds only about 1%: the last
moves are worth little next to the whole game. Searching the last 12 cards
instead of 10 gains nothing more and comes too close to the time limit. On
the usual deals, with discards, nothing changes: 876,784 points against
Greedor on 1,000 deals, against 876,646 before. To search the whole game,
the leaves need a better evaluation, and the hidden hand must be sampled.

## Sampling the opponent's hand

`owl/sampling.py` is the determinization of Perfect-Information Monte
Carlo: it draws random hands for the opponent among the unseen cards, and
plays each of our cards against each of them, three moves deep: our card,
the opponent's reply in that hand, and our best capture on the table left
after the reply. The value of a card is the average, over the draws, of

    gain - risk * reply + future * max(0, next)

Unlike the one-move look-ahead, the reply really changes the table before
our next capture. The draws depend only on the history, so the same position
always gives the same draws; a deadline stops the sampling early on large
deals. `tests/test_sampling.py` checks the replies, the exact case where the
opponent's hand is known, and that the same seed gives the same estimate.

How the opponent is modelled turns out to matter most. On 100 deals per
opponent (seed 2026), the points of Midnight Owl:

| Version | vs Greedy | vs Cautious | Longest move |
| --- | ---: | ---: | ---: |
| one-move look-ahead (the player) | 92,828 | 69,976 | 0.2 s |
| sampling, greedy reply, next after the reply, future 0.2 | 87,666 | 61,474 | 0.4 s |
| sampling, greedy reply, next after the reply, future 0.5 | 90,904 | 62,388 | 0.3 s |
| sampling, greedy reply, next before the reply | 93,342 | 70,704 | 0.4 s |
| sampling, defensive reply, future 0.2 | 91,504 | 72,672 | 0.7 s |
| sampling, defensive reply, future 0.4 | 90,582 | 74,940 | 0.7 s |

A greedy model of the opponent (it always takes its best capture) makes
the player worse: it learns to fear setups that a real opponent would not
spoil. With the next capture computed before the reply, the sampling is the
look-ahead again, with a sampled reply in place of the exact expectation,
and scores the same. A defensive model (the opponent's capture minus what
it leaves us, as the look-ahead does) gains 7% against the cautious player
but loses 2.4% against the greedy one, and on 40 deals against Oracle of
Phantom Hands it scores 37,378 points against the look-ahead's 38,098.

Over the three opponents the defensive sampling is about 1% ahead, within
the noise, and each move takes up to 0.7 s instead of 20 ms, which is risky
on a slower machine. So `USE_SAMPLING` is `False`: the player still plays
the look-ahead, and the sampling waits for a better evaluation of its
leaves.
