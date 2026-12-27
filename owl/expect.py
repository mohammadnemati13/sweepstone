"""Expected values over the opponent's hidden hand.

The opponent holds `hand_size` of the unseen cards; the others were
discarded. With no other information, every set of `hand_size` unseen cards
is equally likely to be its hand. The opponent plays its best card, so what
matters is the expected value of the best card in a random hand: with the
values sorted from the best, `v[0] >= v[1] >= ...`, the best card of the
hand is `v[i]` when the hand holds card `i` and none of the `i` cards before
it, which happens with probability

    C(n - 1 - i, k - 1) / C(n, k)

for `n` unseen cards and a hand of `k`. The sum over `i` is exact, with no
sampling.
"""

from math import comb


def expected_best(values: list[float], hand_size: int) -> float:
    """Returns the expected best of `hand_size` values drawn from `values`.

    The draw is uniform, without replacement. With `hand_size` at least
    `len(values)`, it is the best value; with no values, or an empty hand, 0.
    """
    n = len(values)
    k = min(hand_size, n)
    if k <= 0:
        return 0.0
    ordered = sorted(values, reverse=True)
    if k == n:
        return float(ordered[0])
    total = comb(n, k)
    expected = 0.0
    # The best card cannot be one of the last k - 1: some card above it is in the hand
    for i in range(n - k + 1):
        expected += ordered[i] * comb(n - 1 - i, k - 1)
    return expected / total
