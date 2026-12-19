"""Emit labeled rows for sbf/runner. Use only with the guarded SBF backend."""
MAX = (1 << 64) - 1

# Identical additions show how wrapping, saturation and rejection differ.
ADDITIONS = [(0, 0), (1, 2), (MAX, 0), (MAX, 1), (1 << 63, 1 << 63), (MAX, MAX)]
CASES = {
    1: [
        (0,), (1,), (5, 1, 2, 3, 4, 5, 6, 7, 8), (4, 0, 4, 9, 1, 2, 3, 4, 5),
        (MAX, MAX, 1, 2, 3, 4, 5, 6, MAX), (10, 1, 2, 3, 4, 5, 6, 7, 10),
    ],
    2: ADDITIONS,
    3: ADDITIONS,
    4: ADDITIONS,
    5: [(0, 1), (123, 10), (MAX, 2), (1, MAX), (1, 0), (0, 0)],
    6: [(0,), (1,), (2, 99), (9, 11, 22, 33, 44, 55, 66, 77, 88), (10,), (MAX,)],
    7: [(0,), (42,), (255,), (256,), (1 << 32,), (MAX,)],
    8: [(0, 0), (9, 2), (MAX, MAX), (MAX, 0), (0, 1), (1, MAX)],
    9: [(0, MAX), (MAX, 1), (MAX, 2), (1 << 32, 1 << 32), (MAX >> 32, MAX >> 32), (7, 9)],
    10: [(0, MAX), (MAX, 0), (42, 42), (0, 0), (3, 1), (1 << 63, MAX)],
}


def expected(row):
    op, a, b = row[:3]
    extra = 0
    if op == 1:
        kept = [x for x in row[2:] if x >= a]
        value, extra = sum(kept) & MAX, len(kept)
    elif op == 2:
        value = (a + b) & MAX
    elif op == 3:
        value = min(a + b, MAX)
    elif op == 4:
        value = a + b
    elif op == 5 and b:
        value, extra = divmod(a, b)
    elif op == 6 and a < len(row):
        value = row[a]
    elif op == 7 and a <= 255:
        value = a
    elif op == 8:
        value = a - b
    elif op == 9:
        value = a * b
    elif op == 10:
        value, extra = sorted((a, b))
    else:
        return (0,) * 6
    if not 0 <= value <= MAX:
        return (0,) * 6
    return 1, value, extra, 0, 0, 0


def main():
    # Generate six inputs per operation.
    for op, cases in CASES.items():
        for index, args in enumerate(cases, 1):
            row = (op, *args) + (0,) * (9 - len(args))
            print(f"op{op:02}-{index:02}", *row, *expected(row))


if __name__ == "__main__":
    main()
