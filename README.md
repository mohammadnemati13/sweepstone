# Midnight Owl

A player for *Sweepstone*, the project work of the Computational Intelligence
course at Politecnico di Torino (2026/27), by Mohammad Nemati (s360056).

## The game

Sweepstone is a card game for two. The deck has one card for each number from
1 to C, and C goes from 10 to 100 in the competition. Both players get the
same number of cards, and the rest are put aside unseen. The table starts
empty, and the players take turns playing one card face up. If some cards on
the table add up exactly to the card played, the player captures them along
with it; if several sets do, the one with the fewest cards is taken. Otherwise
the card stays on the table. With 3, 5 and 9 on the table, playing 8 captures
the 3 and the 5.

Captured cards score their face value at the end, except that powers of two
count double and primes count as negative: 8 is worth 16, 7 is worth -7, and
2, which is both, is worth -4. Cards left on the table score for nobody.

## Strategy

The ranking counts each player's own points, so the player tries above all
to score.

1. **Look-ahead.** Each card in hand is worth `gain - 0.5 * reply + 0.3 * next`:
   the points it captures now, the opponent's expected best reply over all
   the hands it may hold, and our best capture on the next move. On a tie,
   the smallest card is better.
2. **Middle of the game.** The 5 best cards are searched 3 moves deep with
   max^n, against 10 sampled hands of the opponent. Where the search stops,
   each side is credited with 0.3 of its best next capture. The card with
   the best average, plus half of its look-ahead value, is played.
3. **End of the game.** The last 10 cards are searched exhaustively, against
   every hand the opponent may hold, or a sample of 10 if there are more.
4. **Traps and primes.** A card the opponent left on the table, capturing
   nothing, is often a trap: the unseen cards that capture it now count as 3
   times more likely in its hand. A prime that captures nothing gets a bonus
   of 0.2 of its value, so that it is played before it is forced to capture.
5. **Greedy opponents.** If none of the opponent's first 4 moves, or later
   ones, left a better capture that it could make, it is taken as greedy. Its
   replies are then known, and the search goes 5 moves deep. Point 4 is not
   used.
6. **Safety.** The search stops 0.8 s after the start of the move, out of the
   2 s allowed, and uses the hands it has finished, or the look-ahead if there
   is none. If the engine raises an exception, the player plays the best
   capture, or the smallest card. The garbage collector is off, as it stopped
   some moves for 0.35 s.

## Files

- `player.py`: the player.
- `owl/`: the rules, the tracking of the hidden cards, and the search.
- `tools/arena.py`: plays many random deals against other players.
- `tests/test_owl.py`: the tests.

From `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
    uv run python submissions/mohammadnemati13/tools/arena.py --benchmark --jobs 4

## Results

200 random deals per opponent, each player moving first once (seed 2026):

| Opponent | Midnight Owl | Opponent |
| --- | ---: | ---: |
| Greedor the Collector | 196,916 | 64,248 |
| Reference Cautious | 158,230 | 95,820 |

The change in our own points on deals not used for tuning, with one standard
error (the Oracle of Phantom Hands is the stronger example of the course):

| Change | Greedor | Cautious | Oracle |
| --- | ---: | ---: | ---: |
| Search 3 moves deep | +1.4% ± 1.1 | +7.1% ± 1.5 | +6.6% ± 2.3 |
| `next` weight 0.3, not 0.2 | +0.2% ± 0.4 | +1.5% ± 0.7 | |
| Traps of the opponent | -0.5% ± 0.5 | +2.4% ± 0.7 | +0.5% ± 1.5 |
| Primes played early | -1.0% ± 0.8 | +5.1% ± 1.4 | +6.4% ± 2.2 |
| Greedy opponents recognized | +6.1% ± 0.9 | -0.1% ± 0.7 | +1.5% ± 1.2 |
| Guess of the opponent's hand | -0.1% ± 0.2 | +0.1% ± 0.3 | +0.1% ± 1.9 |

The guess of the opponent's hand, from the captures it passed up, gained
nothing and was removed (its code is in commit `104d52f`).
