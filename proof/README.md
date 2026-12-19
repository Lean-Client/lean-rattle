# One arithmetic model, two proof assistants

[Lean](Settlement.lean) and [AnTT](src/Lib.antt) each prove the same 19 named results over natural numbers. AnTT is the proof assistant used by Rattle. For example, if two receipts account for the full raise, `splitBound` proves that allocating the tokens by rounding each share down distributes either the entire allocation or all but one base unit. The same bound applies to their refunds.

| [Operation](../PROTOCOL.md) | What the statements establish |
|---|---|
| 1 | Raising more funds cannot decrease the limit for a fixed wallet percentage and soft cap. |
| 2 | The quotient obeys both floor bounds. Two receipts splitting a positive raise leave at most one unit unallocated. |
| 3, 4 | With positive effective input reserves, the curve product never decreases. Its increase is strictly less than the new effective input reserve. This bound precedes compounding. With ordered fees and at most 10,000 bps compounded, net amount, compounded amount, LP accrual and protocol fee sum to the fee basis. |
| 5, 6 | Holding reserves and share supply fixed, the deposit ceiling and withdrawal floor differ by at most one unit. |
| 7 | The inverse of the rounded 5% fee gives the largest gross with the requested net debit. Clipping it to an adequate budget preserves that debit. |
| 8, 9 | The protocol rate is at most half the pool rate. Vesting after the cliff is monotone in completed periods. |
| 10 | A covered vault reconciles exactly. A liability sum above the 64-bit maximum exceeds every 64-bit balance. Apply to each side independently. |
| 11, 12, 13 | Rent fits the modeled balance width. The saturated total charge includes the supplied priority fee. At fixed reward, increasing cost cannot increase the ranking score. |
| 14 | For a block already within its limits, the remaining capacities characterize which transactions fit the three aggregate limits. |

The models take parsed amounts and specified intermediate results as inputs. They leave open the connection to executable source, machine-width operations, compiler output, account state and deployed behavior. In particular, operations 12 and 13 start after the client's wrapping additions. The two checkers work independently. Matching statement meanings requires human review.

## Replay

Use Bash on Linux, elan with Lean 4.36.0 installed, and the `antt` executable from [Anthropic's pinned source](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt). The full Rattle compiler is unnecessary. Run from the repository root.

```sh
ANTT=/absolute/path/to/antt proof/check.sh
```

The script compares declaration names, checks all 19 Lean theorems and reports their dependencies. It allows only Lean's standard `propext`, `Classical.choice` and `Quot.sound`. AnTT rechecks 33 declarations including definitions and helpers with its fast kernel, native `nat` extension, cache disabled and no axioms enabled. Expect zero rejections and zero holes.
