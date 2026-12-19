"""The game is a graph of 13 possible splits of twelve points."""
from itertools import product

TOTAL = 12
GOAL = TOTAL // 2
MOVES = (2, 3)
LEVELS = [('Warm-up',7,2), ('Switch',10,3), ('Long run',12,6)]


def step(score, amount):
    if score == GOAL or amount not in MOVES or not 0 <= score <= TOTAL:
        raise ValueError('No such move')
    return score + (amount if score < GOAL else -amount)


def label(score, amount):
    return f'byte-{score:02}-pass-{amount}'


def fixtures():
    for score in range(TOTAL+1):
        if score == GOAL:
            continue
        for amount in MOVES:
            src, dst = max(score, TOTAL-score), min(score, TOTAL-score)
            # The caller always puts the sender account first.
            after = src - amount, dst + amount
            if (after[0] if score > GOAL else after[1]) != step(score, amount):
                raise ValueError('incorrect account order')
            yield label(score, amount), (src, dst, amount, 1, src, 1, dst, 1, after[0], 1, after[1])


def solutions(start, length):
    for seq in product(MOVES, repeat=length):
        path = [start]
        for amount in seq:
            if path[-1] == GOAL:
                break
            path.append(step(path[-1], amount))
        if len(path) == length+1 and len(set(path)) == len(path) and path[-1] == GOAL:
            yield seq


if __name__ == '__main__':
    for name, row in fixtures():
        print(name, *row)
