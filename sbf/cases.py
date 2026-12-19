"""Benchmark valid operations uniformly. Check boundary cases separately."""
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vectors"))
from generate import SEED, boundaries, candidate, oracle, row

for op in range(1, 11):
    rng = Random(SEED + op)
    count = 0
    while count < 64:
        args = candidate(op, rng)
        expected = oracle(args)
        if expected[0]:
            count += 1
            print(f"sample-{count:02}", *args, *expected)
    for n, values in enumerate(boundaries(op), 1):
        args = row(op, *values)
        expected = oracle(args)
        print(f"edge-{n:03}", *args, *expected)
