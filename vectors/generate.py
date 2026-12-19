"""Generate byte-for-byte oracle fixtures for parity and native timing."""
from pathlib import Path
from random import Random
from struct import Struct
import sys

sys.dont_write_bytecode = True
from oracle import (FEE_MIN, FEE_MAX, HARD_MAX, KERNELS,
                    MIN_RAISE, REJECT, SOL, U24, U32, U64, oracle)

DEST = Path(__file__).resolve().parents[1] / "build" / "vectors"
SEED = 0x4C45414E
HEADER = Struct("<2Q")
INPUT = Struct("<10Q")
OUTPUT = Struct("<6Q")
DAY = 86_400
FEE_RATES = (FEE_MIN, 1_000_000, 2_500_000, 4_999_999, 5_000_000,
             10_000_000, 10_000_001, 20_000_000, 30_000_000, FEE_MAX)


def row(op, *args):
    if op in KERNELS:
        assert len(args) == KERNELS[op][1]
    return op, *args, *([0] * (9 - len(args)))


def candidate(op, rng):
    """Synthetic magnitude and branch mix. No traffic weights are implied."""
    pick, number = rng.choice, rng.randint
    if op == 1:
        soft = number(MIN_RAISE, 100 * SOL)
        raised = number(0, 2 * soft)
        bps = pick((100, 200, 300, 500, 1000, 10_000))
        limit = max(soft, raised) * bps // 10_000
        return row(op, soft, raised, bps, number(0, limit), number(1, limit))
    if op == 2:
        raised = number(SOL, 500 * SOL)
        used = pick((raised, number(MIN_RAISE, raised)))
        return row(op, number(1, raised), raised, used, number(10**10, 10**15))
    if op in (3, 4):
        a, b = number(10**9, 10**14), number(10**9, 10**14)
        va, vb = (0, 0) if rng.getrandbits(1) else (number(0, a), number(0, b))
        return row(op, a, b, va, vb, number(10_000, a // 4),
                   pick(FEE_RATES), pick((0, 5000, 10_000)))
    if op == 5:
        ra, rb = number(10**10, 10**14), number(10**10, 10**14)
        if number(1, 10) == 1:
            ra, rb = pick(((ra, 0), (0, rb)))
        return row(op, number(0, ra // 5), number(0, rb // 5), ra, rb,
                   number(10**9, 10**14), 1)
    if op == 6:
        total = number(10**9, 10**14)
        return row(op, number(1, total), number(1, 10**14), number(1, 10**14), total, 0, 0)
    if op == 7:
        hard = pick((HARD_MAX, number(MIN_RAISE, HARD_MAX)))
        return row(op, number(MIN_RAISE, 2 * hard), hard)
    if op == 8:
        mode, periods = number(0, 2), number(1, 500)
        cliff, freq = number(10_000_000, 100_000_000), pick((1, 60, 3600))
        reduction = (0, number(1, (cliff - FEE_MIN) // periods), number(1, 50))[mode]
        activation = 1_800_000_000
        now = activation + number(-1, periods + 1) * freq
        return row(op, mode, cliff, periods, freq, reduction, activation, now,
                   number(0, 10**6), number(0, U24))
    if op == 9:
        cliff, periods = 1_800_000_000, number(1, 365)
        now = cliff + number(-DAY, 2 * periods * DAY)
        return row(op, cliff, DAY, number(0, 10**13), number(0, 10**12), periods, now)
    if op == 10:
        def vault():
            res = number(1, 10**14)
            owed, fees, extra = (number(0, res // 20) for _ in range(3))
            return res + owed + fees + extra, res, owed, fees
        return row(op, *vault(), *vault())
    if op == 11:
        rate, threshold = pick(((2_575, 1), (3_480, 2), (6_960, 1)))
        old = pick((0, 80, 165, 744, 1024, number(0, 65_536)))
        new = pick((old, old, 0, number(0, 65_536)))
        old_min, new_min = ((128 + n) * rate * threshold for n in (old, new))
        before = number(1, 2 * old_min)
        after = pick((0, before, new_min, new_min - 1, number(0, 2 * new_min)))
        return row(op, before, old, after, new, rate, threshold)
    if op == 12:
        return row(op, number(0, 1), number(1, 2_000_000), number(1, 2**27),
                   pick((32_768, 65_536, 262_144)), number(0, 5_000_000), number(1, 12))
    if op == 13:
        return row(op, number(1, 4), number(0, 2), number(0, 1), number(0, 1),
                   number(1, 32), number(1, 4096), number(1, 1_400_000),
                   number(1, 2**26), number(0, 5_000_000))
    if op == 14:
        used = number(0, 50_000_000)
        return row(op, used, number(0, 50_000_000), number(0, min(used, 20_000_000)),
                   number(1, 2_000_000), pick((0, 0, 165, number(0, 20_971_520))))
    raise ValueError(op)


def boundaries(op):
    """Known discontinuities plus adversarial arithmetic cases."""
    m, cap = MIN_RAISE, HARD_MAX
    if op == 1:
        for soft, raised in ((m - 1, m), (m, m - 1), (m, m), (m, m + 1), (m, U64)):
            for rate in (0, 1, 200, 10_000, 10_001):
                limit = max(soft, raised) * rate // 10_000
                if limit <= U64:
                    for paid in (0, max(0, limit - 1), limit, U64):
                        yield soft, raised, rate, paid, 1
        yield m, 0, 200, m, 0
    elif op == 2:
        for paid, raised in ((0, 0), (1, 0), (0, 3), (1, 3), (3, 3), (4, 3),
                             (1, U64), (U64 - 1, U64), (U64, U64)):
            for used in (0, 1, raised, U64):
                yield paid, raised, used, U64
        yield 1, 3, 2, 5
        yield 1, 10, 11, 5
    elif op in (3, 4):
        for fee in (FEE_MIN - 1, *FEE_RATES, FEE_MAX + 1):
            for compound in (0, 1, 9_999, 10_000, 10_001):
                yield 10**11, 10**12, 0, 0, 10**9 + 1, fee, compound
        for a, b, va, vb in ((0, 0, 0, 0), (0, 10**10, SOL, 0), (SOL, 1, 0, SOL),
                              (U64, 17, 1, 0), (17, U64, 0, 1), (1, U64, 0, 0),
                              (U64 - 10, U64, 0, 0), (U64 // 2, U64, 0, 0)):
            for size in (0, 1, 2, 10, 11, U64 // 2, U64):
                yield a, b, va, vb, size, 10_000_000, 10_000
    elif op == 5:
        for a, b in ((0, 0), (1, 3), (10, 10), (U64, 1), (1, U64), (U64, U64)):
            for ra, rb in ((0, 0), (0, 1), (1, 0), (1, 2), (U64, U64)):
                for total in (0, 1, 3, U64):
                    yield a, b, ra, rb, total, 0
        for minimum in (1, 2, 3, 4):
            yield 5, 7, 2, 3, 1, minimum
    elif op == 6:
        for total in (0, 1, 3, U64):
            for burned in (0, 1, 2, total, U64):
                for a, b in ((0, 0), (1, 0), (2, 7), (U64, U64)):
                    yield burned, a, b, total, 0, 0
        for minima in ((3, 6), (4, 6), (3, 7)):
            yield 1, 10, 20, 3, *minima
    elif op == 7:
        for raised in (0, 1, m - 1, m, m + 1, cap - 1, cap, cap + 1, U64):
            for hard in (0, m - 1, m, cap - 1, cap, cap + 1, U64):
                yield raised, hard
        # Lean's 5% rounding steps and the two Pump fee ceilings.
        for center in (m, SOL, 10 * SOL, cap):
            for offset in range(-25, 26):
                yield center + offset, cap
    elif op == 8:
        for mode in (0, 1, 2, 3):
            for clock in (0, 99, 100, 101, 102, U64):
                for freq in (0, 2):
                    yield mode, FEE_MAX, 31, freq, 1, 100, clock, U24, U24
        for va, vfc in ((0, 0), (1, 1), (U24, U24), (U24 + 1, 1), (1, U24 + 1)):
            for n in (0, 1, 2, 63, 65_535, 65_536):
                for reduction in (0, 1, 9_999, 10_000, 10_001):
                    yield 2, FEE_MAX, n, 1, reduction, 0, n, va, vfc
        for cliff in (FEE_MIN - 1, FEE_MIN, FEE_MAX, FEE_MAX + 1):
            for reduction in (cliff // 2, cliff // 2 + 1, U64):
                yield 1, cliff, 2, 1, reduction, 0, 2, 0, 0
    elif op == 9:
        for now in (0, 9, 10, 11, 20, 21, U64):
            for freq in (0, 1, 10, U64):
                for per in (0, 1, U64):
                    yield 10, freq, 1, per, 2, now
        yield U64, 0, 0, 1, U64, U64
    elif op == 10:
        sides = ((0, 0, 0, 0), (9, 7, 1, 2), (10, 7, 1, 2), (11, 7, 1, 2),
                 (U64, U64, 0, 0), (U64, U64 - 1, 0, 1),
                 (U64, U64, 1, 0), (U64, 0, U64, 1))
        for a in sides:
            for b in sides:
                yield a + b
    elif op == 11:
        for size in (0, 165, 10_485_760):
            minimum = (128 + size) * 2_575
            for before in (0, 1, minimum - 1, minimum):
                for after in (0, 1, minimum - 1, minimum, minimum + 1):
                    for new in (size, size + 1):
                        yield before, size, after, new, 2_575, 1
        for rate in (0, U32, U32 + 1):
            for threshold in (0, 1, 2, 3):
                yield 1, 1, 1, 1, rate, threshold
    elif op == 12:
        cutoff = U64 // 1_400_000
        for v1 in (0, 1, 2):
            for loaded in (0, 1, 2**26, 2**26 + 1, U32, U32 + 1):
                for heap in (32_767, 32_768, 32_769, 262_144, 262_145):
                    yield v1, 1_400_000, loaded, heap, 1, 1
        for price in (0, 1, cutoff - 1, cutoff, cutoff + 1, U64 - 5000, U64):
            for cu in (0, 1, 1_399_999, 1_400_000, 1_400_001, U32, U32 + 1):
                for v1 in (0, 1):
                    yield v1, cu, 1, 32_768, price, 1
        for sigs in (0, 1, 65_535, 65_536):
            yield 1, 0, 0, 32_768, 1, sigs
    elif op == 13:
        for loaded in (0, 1, 32_767, 32_768, 32_769, 2**26, 2**26 + 1):
            for size in (0, 3, 4, 65_534, 65_535, 65_536, U64):
                yield 1, 0, 0, 0, 1, size, 0, loaded, 0
        for signers in (0, 1, 12, 13):
            for fee in (0, 2**40 - 2501, 2**40, U64 - 2500, U64 - 2499, U64):
                yield signers, 0, 0, 0, 0, 0, 1, 1, fee
        for count in (0, 16_320, 16_321):
            for writes in (0, 64, 65):
                for units in (1_400_000, 1_400_001):
                    yield 1, count, count, count, writes, 4, units, 1, 1
    elif op == 14:
        for capacity in (50_000_000, 20_000_000):
            for used in (0, capacity - 1, capacity, capacity + 1):
                for delta in (0, 1, 2, capacity, capacity + 1, U32, U32 + 1):
                    yield used, 0, 0, delta, 0
                    yield 0, used, 0, 0, delta
                    yield 0, 0, used, delta, 0


def corpus(op, rng):
    timed = []
    while len(timed) < 1024:
        v = candidate(op, rng)
        if oracle(v) != REJECT:
            timed.append(v)
    edges = dict.fromkeys(row(op, *args) for args in boundaries(op))
    assert len(edges) < 288
    # Add unique mutations around valid values. Sample u64 extremes, the
    # neighboring integers and completely new 64-bit values.
    argc = KERNELS[op][1]
    while len(edges) < 288:
        v = list(rng.choice(timed))
        for _ in range(rng.randint(1, argc)):
            i = rng.randint(1, argc)
            v[i] = rng.choice((0, 1, 2, U64, U64 - 1, (v[i] - 1) & U64,
                               (v[i] + 1) & U64, rng.getrandbits(64)))
        edges[tuple(v)] = None
    return timed, list(edges)


def emit(name, rows):
    assert 1 <= len(rows) <= 4096
    answers = [oracle(r) for r in rows]
    data = HEADER.pack(1, len(rows)) + b"".join(INPUT.pack(*r) for r in rows)
    (DEST / (name + ".bin")).write_bytes(data)
    (DEST / (name + ".out")).write_bytes(b"".join(OUTPUT.pack(*r) for r in answers))
    print(f"{name:>4}  {len(rows):>4} rows  {answers.count(REJECT):>4} rejections")


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    all_edges = []
    for op in range(1, 15):
        timed, edges = corpus(op, Random(SEED + op))
        emit(f"{op:02}", timed)
        all_edges.extend(edges)
    all_edges.extend(row(op) for op in (0, *range(15, 77), U64))
    assert len(set(all_edges)) == len(all_edges) == 4096
    emit("edge", all_edges)


if __name__ == "__main__":
    main()
