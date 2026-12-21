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
| `tools/check_rules.py` | Checks `owl/rules.py` against the framework (run from `project-work`). |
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
