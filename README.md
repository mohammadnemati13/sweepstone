# Midnight Owl

A player for *Sweepstone*, the project work of the Computational Intelligence
course at Politecnico di Torino (2026/27), by Mohammad Nemati (s360056).

## Strategy

The ranking counts each player's own points, so the player tries above all
to score. For every card in its hand it looks one move ahead and weighs:

- the points the card captures now;
- the points the opponent is expected to capture in reply, computed
  exactly over all the hands it may hold among the unseen cards;
- the best capture our remaining cards could make on our next move.

It plays the card that maximizes `gain - 0.5 * reply + 0.2 * next`, the
smallest card on a tie. The opponent's captures and hand size are rebuilt
from the history of the game.

The last 10 cards are searched exhaustively with max^n. When no card was
discarded, the opponent's hand is known; otherwise, if the unseen cards
leave it at most 10 possible hands, each one is searched and the card best
on average is played; if they leave more, a sample of 10 hands is searched.
One memo serves the whole game, so each move reuses the positions searched
on the last one.

Each move has 2 s. The search stops 0.8 s after the start of the move and
falls back on the look-ahead. The garbage collector is turned off: its full
collections over the cached captures stopped some moves for 0.35 s. The
slowest move in the benchmark takes about 0.6 s.

## Files

- `player.py`: the player.
- `owl/rules.py`: the rules, reimplemented on frozen sets and cached.
- `owl/tracker.py`: what the player knows of the hidden cards, and the
  opponent's expected reply.
- `owl/search.py`: the state of a game and the max^n search.
- `tools/arena.py`: plays the player on many random deals against Greedor,
  the Oracle of Phantom Hands, and reference opponents (random, greedy,
  cautious); `--details` splits the points by deck size and game quarter.
- `tests/test_owl.py`: the tests of the engine and of the player.

From `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
    uv run python submissions/mohammadnemati13/tools/arena.py --benchmark --jobs 4

## Results

200 random deals per opponent, each player moving first once (seed 2026):

| Opponent | Midnight Owl | Opponent |
| --- | ---: | ---: |
| Greedor the Collector | 179,894 | 91,972 |
| Reference Cautious | 141,534 | 97,306 |

Against the Oracle of Phantom Hands, the stronger example player of the
course, on the first 80 of these deals: 61,586 points to its 66,938 (it
thinks 0.75 s per move, so its points vary a little from run to run).
