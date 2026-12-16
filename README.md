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

## Results

| Opponent | Midnight Owl | Opponent |
| --- | ---: | ---: |
| Greedor the Collector (qualification, 5 deals) | 672 | 502 |
| Chaos Monkey (same deals) | 1,176 | 124 |
