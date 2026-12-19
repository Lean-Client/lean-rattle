# Benchmark protocol

## Data format

All amounts are integers. Each input begins with two little-endian unsigned 64-bit words, the repetition count and row count. Each row has ten words, the operation number followed by its arguments and zero padding. Supported inputs have one to 4,096 rows and a positive repetition count. A single pass returns six words per row. The first is one for success or zero for rejection. Unused output words are zero. A rejected row has six zeros.

| Op | Decision | Inputs in order | Outputs after success flag |
|---:|---|---|---|
| 1 | Wallet allowance | soft cap, raised, cap bps, prior contribution, request | limit, available, fits |
| 2 | Receipt claim | contribution, raised, accepted, purchased | tokens, excess SOL |
| 3 | Input fee swap | real in, real out, virtual in, virtual out, net deposit, fee ppb, compounding bps | payout, new in, new out, LP fee, protocol fee |
| 4 | Output fee swap | same as 3 | same as 3 |
| 5 | Add liquidity | deposit A, deposit B, reserve A, reserve B, liquidity, minimum shares | new shares, cost A, cost B |
| 6 | Remove liquidity | shares, reserve A, reserve B, liquidity, minimum A, minimum B | withdrawal A, withdrawal B |
| 7 | Fresh Pump.fun purchase | raised, hard cap | token units, accepted, Lean fee, curve spend including Pump fees, excess |
| 8 | Fee schedule | mode, cliff, periods, frequency, reduction, activation, now, volatility, control | base, variable, total rate, protocol rate |
| 9 | Unlock schedule | cliff, frequency, cliff amount, per period, periods, now | unlocked amount |
| 10 | Two-vault coverage | balance, reserves, LP liability and protocol liability for A then B | surplus A, surplus B |
| 11 | Rent transition | old balance, old bytes, new balance, new bytes, rent rate, threshold | old minimum, new minimum, allowed |
| 12 | Budget and fee | message v1 flag, CU requested, loaded bytes, heap bytes, price or fee, signatures | capped CU, loaded limit, priority, total |
| 13 | Leader ranking | signers, three precompile counts, writes, data length, CU, loaded bytes, priority fee | cost, score |
| 14 | Block capacity | block CU, allocation, peak prior writable-account CU, new CU, new allocation | fits, resulting block CU, allocation, peak CU |

The validator operations use the [Bank](https://github.com/Lean-Client/lean-Solana-client/blob/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana/Bank.lean) and [Leader](https://github.com/Lean-Client/lean-Solana-client/blob/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana/Leader.lean) rules after decoding. Inputs include counts and the maximum prior cost of any written account. This measures arithmetic after lookup. It excludes network traffic, account loading, scheduling queues, signature checks and consensus. The older priority-fee rounding addition and the leader's reward addition use the original 64-bit wrapping behavior.

Token units mean the smallest divisible units. SOL amounts are lamports. Fee rates in ppb use a denominator of one billion. Basis points use ten thousand. Op 1 checks available capacity only. A minimum deposit check belongs to the instruction processor. Op 2 takes prevalidated receipt totals. Op 7 uses the [published launch snapshot](https://github.com/Lean-Client/lean-launch/blob/6336c53035839d27d588bab7361b10e0d1a5a0bf/PUMP.md). It cannot price a live curve.

## Comparison rules

- Use full-width intermediates for products of two unsigned 64-bit amounts. Reject overflow of a stored result except where the pinned client specifies wrapping or saturation. Apply the original floor and ceiling rules separately.
- Compare full rows before timing. Include failed and near-limit cases in parity checks. Use valid varied inputs for each timed operation.
- With multiple passes, process rows in cyclic order starting at the pass number modulo the row count. Output one checksum, the sum of all result words modulo 2⁶⁴. The checksum keeps results observable while avoiding a large output stream. Full row equality is the correctness check.
- Separate binary start-up and host costs from Solana compute units. A Linux executable has no Solana compute-unit measurement. A shared-source build using a different backend is a separate experiment.
- Arithmetic agreement on finite inputs cannot establish a universal theorem, authorization checks, custody, settlement or price behavior on a live network. Identify the compiler, scope and proof mode for every claim.
