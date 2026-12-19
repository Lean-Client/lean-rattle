"""Reference outputs for the portable kernel ABI, using unbounded Python integers.

The input domain is ten little-endian unsigned 64-bit words. A failed calculation
returns six zero words. A successful calculation starts with 1.

Sources:
  Lean-Client/lean-amm    48b7491  LeanAmmV2/{Fees,Program}.lean
  Lean-Client/lean-launch 6336c53  LeanLaunch/{CreatorCap,Program,PumpMath,Pump}.lean
  Lean-Client/lean-Solana-client ab94d3d  lib/Solana/{Bank,SbpfBase,Leader}.lean
"""
U64 = 2**64 - 1
U32 = 2**32 - 1
SOL = 10**9
MIN_RAISE = 10_000_000
HARD_MAX = 91_492_610_144
INVENTORY = 793_100_000_000_000
FEE_MIN = 500_000
FEE_MAX = 890_000_000
U24 = 2**24 - 1
REJECT = (0,) * 6


class Rejection(ValueError):
    """The kernel would reject this input or encounter arithmetic overflow."""


def require(ok):
    if not ok:
        raise Rejection()


def checked(value):
    require(0 <= value <= U64)
    return value


def ceil_div(n, d):
    return -(-n // d)


def wallet(soft, raised, bps, paid, request):
    require(soft >= MIN_RAISE and 1 <= bps <= 10_000)
    limit = max(soft, raised) * bps // 10_000
    left = max(limit - paid, 0)
    return limit, left, int(request <= left)


def claim(paid, raised, used, purchased):
    require(raised > 0 and paid <= raised and used <= raised)
    return paid * purchased // raised, paid * (raised - used) // raised


def protocol(rate):
    return min(rate // 2, 2_500_000) + max(rate - 10_000_000, 0) // 10


def split(amount, rate, compound):
    charged = ceil_div(amount * rate, 10**9)
    share = ceil_div(amount * protocol(rate), 10**9)
    require(share <= charged < amount)
    reinvested = (charged - share) * compound // 10_000
    return amount - charged, reinvested, charged - share - reinvested, share


def swap(r_in, r_out, v_in, v_out, amount, rate, compound, *, fee_on_input):
    require(FEE_MIN <= rate <= FEE_MAX and compound <= 10_000)
    x, y = checked(r_in + v_in), checked(r_out + v_out)
    require(x > 0 and y > 0)
    net = amount
    if fee_on_input:
        net, reinvested, lp, share = split(amount, rate, compound)

    # Constant product, rounding the residual reserve up. This is equivalent
    # to rounding the outgoing amount down, with different intermediates.
    gross = y - ceil_div(x * y, checked(x + net))
    require(0 < gross < r_out)
    if fee_on_input:
        return gross, r_in + net + reinvested, r_out - gross, lp, share
    out, reinvested, lp, share = split(gross, rate, compound)
    return out, r_in + amount, r_out - gross + reinvested, lp, share


def add(a, b, ra, rb, total, minimum):
    require(total > 0 and ra + rb > 0)
    sides = ((a, ra), (b, rb))
    # Each individual share must fit, including the non-limiting side.
    issued = min(checked(n * total // r) for n, r in sides if r)
    require(issued > 0 and issued >= minimum)
    cost_a, cost_b = ceil_div(issued * ra, total), ceil_div(issued * rb, total)
    require(cost_a <= a and cost_b <= b)
    return issued, cost_a, cost_b


def remove(burned, ra, rb, total, min_a, min_b):
    require(0 < burned <= total)
    a, b = burned * ra // total, burned * rb // total
    require(a >= min_a and b >= min_b)
    return a, b


def purchase_cost(tokens):
    base = 30 * SOL * tokens // (1_073_000_000_000_000 - tokens) + 1
    return base + ceil_div(base * 195, 10_000) + ceil_div(base * 30, 10_000)


def affordable(maximum, budget, price):
    """Largest amount in [0, maximum] with price(amount) <= budget."""
    lo, hi = 0, maximum + 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if price(mid) <= budget:
            lo = mid
        else:
            hi = mid
    return lo


def pump(raised, hard):
    require(raised >= MIN_RAISE and MIN_RAISE <= hard <= HARD_MAX)
    budget = min(raised, hard)
    after_fee = lambda n: n - n // 20
    # Independent of the production inverse formula, fee correction loop,
    # and grossLimit. Search the original integer cost function directly.
    tokens = affordable(INVENTORY, after_fee(budget), purchase_cost)
    spent = purchase_cost(tokens)
    used = affordable(budget, spent, after_fee)
    assert after_fee(used) == spent
    assert 0 <= after_fee(budget) - spent <= 2
    assert tokens == INVENTORY or purchase_cost(tokens + 1) > after_fee(budget)
    return tokens, used, used // 20, spent, raised - used


def schedule(mode, cliff, periods, freq, reduction, activation, now, va, vfc):
    require(mode <= 2 and FEE_MIN <= cliff <= FEE_MAX and periods <= 65_535)
    require(va <= U24 and vfc <= U24)
    require(mode != 1 or periods * reduction <= cliff)
    require(mode != 2 or reduction <= 10_000)
    base = cliff
    if freq and mode:
        k = periods if now < activation else min((now - activation) // freq, periods)
        if mode == 1:
            base -= k * reduction
        else:
            # powFrac specifies a floor on *each* multiplication, including
            # each squaring. A single rounding after exponentiation differs.
            scale = 10**18
            factor, power = scale, (10_000 - reduction) * 10**14
            for bit in reversed(bin(k)[2:]):
                if bit == "1":
                    factor = factor * power // scale
                power = power * power // scale
            base = cliff * factor // scale
    variable = ceil_div(va * va * vfc, 10**11)
    rate = min(base + variable, FEE_MAX)
    return base, variable, rate, protocol(rate)


def vested(cliff, freq, initial, per, periods, now):
    if now < cliff:
        return (0,)
    elapsed = min(periods, (now - cliff) // freq) if freq else periods
    return (initial + elapsed * per,)


def solvent(a, ra, owed_a, fees_a, b, rb, owed_b, fees_b):
    # Since balances are u64, a negative bigint residual rejects an
    # underfunded vault and any overflow in the obligations.
    return a - ra - owed_a - fees_a, b - rb - owed_b - fees_b


def rent(old_balance, old_size, new_balance, new_size, rate, threshold):
    require(max(old_size, new_size) <= 10_485_760 and rate <= U32 and threshold in (1, 2))
    old_min, new_min = ((128 + n) * rate * threshold for n in (old_size, new_size))
    allowed = (new_balance == 0 or new_balance >= new_min
               or (old_size == new_size and new_balance <= old_balance < old_min))
    return old_min, new_min, int(allowed)


def budget(v1, requested, loaded, heap, price_or_fee, signatures):
    # Inputs are already decoded. The modeled bank charges 5000 per signature.
    require(v1 <= 1 and max(requested, loaded) <= U32 and (v1 or loaded))
    require(32_768 <= heap <= 262_144 and heap % 1024 == 0)
    require(1 <= signatures <= 65_535)
    limit = min(requested, 1_400_000)
    if v1:
        priority = price_or_fee
    elif price_or_fee * 1_400_000 > U64:
        priority = U64
    else:
        # Mirror the source's machine-word addition, including at the
        # largest micro-lamport price that passes the product guard.
        priority = ((price_or_fee * limit + 999_999) & U64) // 1_000_000
    return limit, min(loaded, 2**26), priority, min(U64, priority + 5_000 * signatures)


def priority(signers, ed, k1, r1, writes, data, units, loaded, tip):
    require(1 <= signers <= 12 and max(ed, k1, r1) <= 16_320)
    require(writes <= 64 and units <= 1_400_000 and loaded <= 2**26)
    auth_cost = 720 * signers + 2_400 * ed + 6_690 * k1 + 4_800 * r1
    pages = ceil_div(max(loaded, 1), 32_768)
    cost = auth_cost + 300 * writes + min(data, 65_535) // 4 + units + 8 * pages
    # Leader.priority adds in UInt64 before applying the 40-bit cap.
    reward = (tip + 2_500 * (signers + ed + k1 + r1)) & U64
    score = min(reward, 2**40 - 1) * 1_000_000 // (cost + 1)
    return cost, score


def fits(block, allocated, hottest, units, space):
    require(max(block, allocated) <= 50_000_000 and hottest <= 20_000_000)
    require(max(units, space) <= U32)
    admitted = (units <= min(50_000_000 - block, 20_000_000 - hottest)
                and space <= 50_000_000 - allocated)
    return int(admitted), block + units, allocated + space, hottest + units


KERNELS = {
    1: (wallet, 5),
    2: (claim, 4),
    3: (lambda *v: swap(*v, fee_on_input=True), 7),
    4: (lambda *v: swap(*v, fee_on_input=False), 7),
    5: (add, 6),
    6: (remove, 6),
    7: (pump, 2),
    8: (schedule, 9),
    9: (vested, 6),
    10: (solvent, 8),
    11: (rent, 6),
    12: (budget, 6),
    13: (priority, 9),
    14: (fits, 5),
}


def oracle(row):
    if row[0] not in KERNELS:
        return REJECT
    kernel, argc = KERNELS[row[0]]
    try:
        fields = kernel(*row[1:argc + 1])
        return (1, *map(checked, fields), *([0] * (5 - len(fields))))
    except Rejection:
        return REJECT
