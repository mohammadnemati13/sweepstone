"""The rules of Sweepstone, reimplemented for speed.

`sweepstone.determine_capture` is called thousands of times per move once
the player starts looking ahead. This module computes the same captures on
frozen sets, so that the results can be cached and reused across moves and
games of the same match.
"""

from functools import lru_cache

type Table = frozenset[int]


def is_prime(n: int) -> bool:
    """Returns whether `n` is a prime number."""
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def card_value(card: int) -> int:
    """Returns the points of `card`: doubled if a power of two, negated if prime.

    1 is not counted as a power of two: it is worth 1.
    """
    value = card
    if card > 1 and card & (card - 1) == 0:
        value *= 2
    if is_prime(card):
        value = -value
    return value


def _pick(
    numbers: tuple[int, ...],
    prefix: list[int],
    table: Table,
    start: int,
    remainder: int,
    size: int,
) -> tuple[int, ...] | None:
    """Picks `size` cards of `numbers[start:]` that sum to `remainder`.

    `numbers` is sorted, so the first solution found is the one with the
    smallest cards; `prefix[i]` is the sum of the first `i` numbers. Once
    one card is missing, it can only be `remainder`: a lookup replaces a scan.
    """
    if size == 1:
        if remainder in table and (start == 0 or remainder > numbers[start - 1]):
            return (remainder,)
        return None
    total = len(numbers)
    # Even the largest cards are not enough
    if prefix[total] - prefix[total - size] < remainder:
        return None
    for i in range(start, total - size + 1):
        # The smallest cards left are already too much
        if prefix[i + size] - prefix[i] > remainder:
            return None
        rest = _pick(numbers, prefix, table, i + 1, remainder - numbers[i], size - 1)
        if rest is not None:
            return (numbers[i], *rest)
    return None


@lru_cache(maxsize=1_000_000)
def capture(table: Table, card: int) -> Table:
    """Returns the cards `card` captures on `table`, itself included.

    The same result as `sweepstone.determine_capture`: the subset with the
    fewest cards, and among those the one with the smallest card. An empty
    set if the card captures nothing. Results are cached: the same table
    and card come back again and again while looking ahead.
    """
    numbers = tuple(sorted(c for c in table if c <= card))
    prefix = [0]
    for n in numbers:
        prefix.append(prefix[-1] + n)
    for size in range(1, len(numbers) + 1):
        # The `size` smallest cards are already too much
        if prefix[size] > card:
            break
        subset = _pick(numbers, prefix, table, 0, card, size)
        if subset is not None:
            return frozenset(subset) | {card}
    return frozenset()


def table_after(table: Table, card: int) -> Table:
    """Returns the table after `card` is played on it."""
    captured = capture(table, card)
    if captured:
        return table - captured
    return table | {card}


def gain(deck: dict[int, int], table: Table, card: int) -> int:
    """Returns the points that playing `card` on `table` captures."""
    return sum(deck[c] for c in capture(table, card))
