# Midnight Owl

A player for *Sweepstone*, the project work of the Computational Intelligence
course at Politecnico di Torino (2026/27), by Mohammad Nemati (s360056).

## Strategy

The ranking counts each player's own points, so the player tries above all
to score. For every card in its hand it first looks one move ahead and weighs:

- the points the card captures now;
- the points the opponent is expected to capture in reply, computed
  exactly over all the hands it may hold among the unseen cards;
- the best capture our remaining cards could make on our next move.

The value of a card is `gain - 0.5 * reply + 0.3 * next`; on a tie, the
smallest card is better. The opponent's captures and hand size are rebuilt
from the history of the game.

The 5 best cards are then searched 3 moves deep with max^n, against 10
sampled hands of the opponent. Where the search stops, each side is credited
with 0.3 of its best next capture, so that the table left behind counts. The
player plays the card with the best average, plus half of its value above.

The last 10 cards are searched exhaustively with max^n. When no card was
discarded, the opponent's hand is known; otherwise, if the unseen cards
leave it at most 10 possible hands, each one is searched and the card best
on average is played; if they leave more, a sample of 10 hands is searched.
One memo serves the whole game, so each move reuses the positions searched
on the last one.

Each move has 2 s. The search stops 0.8 s after the start of the move and
falls back on the look-ahead. The garbage collector is turned off: its full
collections over the cached captures stopped some moves for 0.35 s.

## Files

- `player.py`: the player.
- `owl/rules.py`: the rules, reimplemented on frozen sets and cached.
- `owl/tracker.py`: what the player knows of the hidden cards, and the
  opponent's expected reply.
- `owl/search.py`: the state of a game and the max^n search.
- `tools/arena.py`: plays the player on many random deals against Greedor,
  the Oracle of Phantom Hands, and reference opponents (random, greedy,
  cautious); `--details` splits the points by deck size and game quarter,
  and `--set NAME=VALUE` tries another weight.
- `tests/test_owl.py`: the tests of the engine and of the player.

From `project-work`:

    uv run pytest submissions/mohammadnemati13/tests
    uv run python submissions/mohammadnemati13/tools/arena.py --benchmark --jobs 4

## Results

200 random deals per opponent, each player moving first once (seed 2026):

| Opponent | Midnight Owl | Opponent |
| --- | ---: | ---: |
| Greedor the Collector | 181,102 | 97,924 |
| Reference Cautious | 149,830 | 101,890 |

Each idea was tuned on some deals and checked on others. The change in our
own points, with one standard error:

| Change | Greedor | Cautious | Oracle |
| --- | ---: | ---: | ---: |
| Search 3 moves deep | +1.4% ± 1.1 | +7.1% ± 1.5 | +6.6% ± 2.3 |
| `next` weight 0.3, not 0.2 | +0.2% ± 0.4 | +1.5% ± 0.7 | |
| Guess of the opponent's hand | -0.1% ± 0.2 | +0.1% ± 0.3 | +0.1% ± 1.9 |

The Oracle of Phantom Hands is the stronger example player of the course. On 80
deals, the search took our points from 58,710 to 62,556, against its 62,716.

Two ideas gained nothing and are not used: guessing the opponent's hand from
the captures it passed up (`HAND_EVIDENCE` in `player.py`), and counting our
next capture by the chance that it survives the opponent's reply.
