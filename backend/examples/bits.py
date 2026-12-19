"""A small fixed corpus including mixed widths and invalid shifts."""
from itertools import product

MAX = (1 << 64) - 1
for op, a, b in product(range(1, 12), [0, 1, 3, 128, 255, 256, MAX],
                        [0, 1, 7, 8, 63, 64, 65, 127, 128, 256, MAX]):
    answer = None
    if op == 1 and a <= 255 and b < 8:
        answer = (a << b) & 255
    if op == 2 and b < 64:
        answer = a >> b
    if op == 3 and b < 2**32:
        answer = (a << (b % 64)) & MAX
    if op == 4 and b < 2**32:
        answer = a >> (b % 64)
    if op == 5:
        answer = max(0, a-b)
    if op == 6:
        answer = min(MAX, a*b)
    if op == 7:
        answer = (a-b) & MAX
    if op == 8:
        answer = (a*b) & MAX
    if op == 9:
        answer = ((a & b) ^ (~a | b)) & MAX
    if op == 10 and b < 128:
        answer = (a << b) & (2**128-1)
    ok = answer is not None and answer <= MAX
    print(f'bits-{op}-{a}-{b}', op, a, b, int(ok), answer if ok else 0)
