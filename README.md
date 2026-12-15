# Midnight Owl

A player for *Sweepstone*, the project work of the Computational Intelligence
course at Politecnico di Torino (2026/27).

- Author: Mohammad Nemati (s360056)
- Entry point: `player.py`, class `Player`

## Strategy

### Greedy capture

On each turn the player computes, for every card in its hand, the points it
would capture now (the played card included, with the values of
`status.deck`), and plays the card with the most points.

Ties are broken by keeping the valuable cards: among the cards that capture
the same points, the player plays the one that is worth the least itself
(primes first, powers of two last), so that its best cards stay in hand for
a later capture.
