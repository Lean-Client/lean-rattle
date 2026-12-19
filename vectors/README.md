# Reference vectors

From the repository root, run the following with Python 3.

```sh
python3 -B vectors/test_oracle.py
python3 -B vectors/generate.py
```

The generator writes inputs to `build/vectors/*.bin` and the matching six-word answers to `*.out`. The [benchmark protocol](../PROTOCOL.md) defines the wire format. Regenerating each batch uses its own Python `Random` stream seeded with `0x4C45414E + op`. Use the same Python version for exact replay.

Each numbered batch contains 1,024 successful calculations. A valid calculation can still conclude that a request exceeds a wallet limit, a rent transition is disallowed or a transaction does not fit in the block. These synthetic inputs exercise different branches. They do not estimate how often a particular branch occurs in production.

| Operation | Timed workload | Rejected edge rows out of 288 |
|---:|---|---:|
| 1 | 503 requests above the remaining limit | 121 |
| 2 | 519 claims with a nonzero refund | 123 |
| 3 | 540 swaps with zero virtual reserves | 197 |
| 4 | 514 swaps with zero virtual reserves | 206 |
| 5 | 104 deposits with one empty reserve | 192 |
| 6 | Partial withdrawals with varying reserve ratios | 179 |
| 7 | 257 purchases that exhaust the fresh curve | 90 |
| 8 | 343 fixed, 352 linear and 329 exponential schedules | 169 |
| 9 | Daily vesting over 1–365 periods | 47 |
| 10 | Covered vaults with independently sampled liabilities and surpluses | 205 |
| 11 | 377 disallowed rent transitions | 120 |
| 12 | 507 legacy and 517 v1 budget calculations | 162 |
| 13 | Varying signature counts, write sets, loaded pages and priority fees | 182 |
| 14 | 85 block admission refusals | 152 |

`edge.bin` combines the 288 hand-selected and mutated examples per operation with 64 unknown operation numbers. Of these 4,096 untimed rows, 2,209 should be rejected and 1,887 should return a result. Mutations include adjacent integers, zero, full-width random values and the two highest unsigned 64-bit values.

The Python oracle uses unbounded integers, checks narrowed results and models the two explicit machine-word additions in the validator fee and priority calculations. For swaps it rounds up the remaining effective reserve. For Pump it searches the forward cost function twice, first for the largest affordable token amount and then for the corresponding gross booking. These choices let the reference check implementations based on different algebra.

Two external reference points are embedded in the offline tests. The [AMM router fixture](https://github.com/Lean-Client/lean-amm/blob/84e3b1b93e710d05b2aa69d99395f33ac5df3d49/tests/fixtures/router-v2.json) exercises both fee directions and two dust-sized rejections. The [Fair Launch replay](https://github.com/Lean-Client/lean-launch/blob/6336c53035839d27d588bab7361b10e0d1a5a0bf/web/test/replay-fair-launch.mjs#L345-L347) records the full-curve purchase. The [settlement test](https://github.com/Lean-Client/lean-launch/blob/6336c53035839d27d588bab7361b10e0d1a5a0bf/tests/src/pump.rs#L773-L788) supplies a partial purchase where two successive one-lamport increases both become excess.
