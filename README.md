# Lean × Rattle on Solana

An experimental **Rattle compiler for Solana** and a reproducible comparison of Lean, Rust and Rattle. The compiler reads Rattle’s typed intermediate representation, lowers it to LLVM IR and links a native sBPF v3 program.

[Compiler setup](backend/README.md#setup) · [Case study](STUDY.md) · [Benchmark data](backend/results/REPORT.md) · [Validator client](validator/README.md) · [Formal proofs](proof/README.md)

## Native speed and on-chain cost

The Rattle implementation had the lowest median CPU time on all [14 native workloads](results/NATIVE.md). In Solana’s local VM, the lowest median compute cost varied by instruction. Lean led on four, Rust on four and Rattle on two.

[![Median compute units for ten instructions across Lean, Rust and Rattle](backend/results/compute.svg)](backend/results/REPORT.md)

The clearest example is **vault coverage**. On the host CPU, the Rattle calculation took 4.66 ns per decision and Lean took 72.84 ns. In LiteSVM, the corresponding instruction cost 142 compute units in Rattle and 71 in Lean.

The chart uses 64 matched successful inputs per instruction. These isolated measurements include the program wrappers and exclude token transfers and cross-program calls. The Rattle build also includes four validator calculations and additional runtime checks. [View the ranges](backend/results/REPORT.md) or [inspect each sample](backend/results/comparison.tsv).

## Trace an AMM quote

The [quote program](backend/examples/quote.rt) imports the shared AMM module and supports swaps with fees charged on either the input or the output. Its input-fee path computes the fee before applying the constant-product formula. The [recorded input](backend/examples/quote.txt#L2) demonstrates how that affects the result.

| Step | Result in base units |
|---|---:|
| Input amount | 10,000,000 |
| Fee at 5 basis points | 5,000 |
| Amount applied to the curve | 9,995,000 |
| Output amount | 102,879,125,346 |

The fee splits evenly between LPs and the protocol in this example. The input and output assets have different units. [Follow the calculation](STUDY.md#an-input-fee-swap-from-source-to-bytecode) through the reserve updates, emitted code and local VM test.

After [setting up the pinned toolchain](backend/README.md#setup), compile and replay the quote fixtures locally.

```bash
./rattle-sbf doctor
./rattle-sbf test backend/examples/quote.rt backend/examples/quote.txt --module kernels.rt --emit-ir
./rattle-sbf inspect build/quote.so
```

## What the evidence covers

| Area | Evidence |
|---|---|
| [Solana backend](backend/README.md) | The 18,104-byte study program matched the reference on 18,432 inputs, including 2,209 expected rejections. |
| [Atomic account updates](backend/README.md#atomic-quota-reallocation) | A signed two-account example checks stale state, overflow and rollback when only one result succeeds. |
| [Lean validator client](validator/README.md) | The original Bank and Leader definitions matched 4,619 selected inputs for rent, budgets, ranking and block admission. |
| [Lean and AnTT](proof/README.md) | Both proof assistants check 19 arithmetic statements, including fee conservation and bounds on rounding. |

The compiler supports a subset of Rattle with one writable account or two signed state accounts. The proofs cover mathematical models. Compiler correctness, CPI and token transfers remain outside the current scope. All experiments run offline once dependencies are installed.

[Reproduce the CPU runs](REPLAY.md) · [Replay the Solana measurements](backend/BENCHMARK.md) · [Review the ABI](backend/ABI.md) · [Read the limitations](backend/README.md#supported-programs)
