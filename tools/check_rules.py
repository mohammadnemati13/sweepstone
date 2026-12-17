"""Checks `owl/rules.py` against the official rules of the framework.

Run from `project-work`:

    uv run python submissions/mohammadnemati13/tools/check_rules.py
"""

import random
import sys
import time
from pathlib import Path

# project-work, for `import sweepstone`, and the submission directory, for
# `import owl`, as in the competition
HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parents[1]))

import sweepstone  # noqa: E402

from owl import rules  # noqa: E402

TRIALS = 20_000


def main() -> None:
    rng = random.Random(0)

    # Card values: the first 15 cards, as in docs/rules.md
    expected = [1, -4, -3, 8, -5, 6, -7, 16, 9, 10, -11, 12, -13, 14, 15]
    assert [rules.card_value(c) for c in range(1, 16)] == expected

    # Captures: random tables, compared with sweepstone.determine_capture
    cases = []
    for _ in range(TRIALS):
        size = rng.randint(0, 100)
        table = set(rng.sample(range(1, size + 1), rng.randint(0, min(size, 25))))
        card = rng.randint(1, 100)
        table.discard(card)
        cases.append((table, card))

    start = time.perf_counter()
    official = [sweepstone.determine_capture(t, c) for t, c in cases]
    t_official = time.perf_counter() - start

    rules.capture.cache_clear()
    start = time.perf_counter()
    ours = [rules.capture(frozenset(t), c) for t, c in cases]
    t_ours = time.perf_counter() - start

    # The same queries again: while looking ahead, most come from the cache
    start = time.perf_counter()
    for t, c in cases:
        rules.capture(frozenset(t), c)
    t_cached = time.perf_counter() - start

    for (table, card), a, b in zip(cases, official, ours):
        assert a == set(b), f"table={sorted(table)} card={card}: {a} != {set(b)}"

    print(f"{TRIALS} captures identical to sweepstone.determine_capture")
    print(f"official:            {t_official:.3f} s")
    print(f"owl.rules (first):   {t_ours:.3f} s")
    print(f"owl.rules (cached):  {t_cached:.3f} s")


if __name__ == "__main__":
    main()
