[Overview](README.md) · [Compiler](backend/README.md) · [Reproduction guide](REPLAY.md)

# Lean × Rattle on Solana — the case study

We ported 14 decisions from **Lean AMM v2**, **Fair Launch** and the **Lean Solana validator client** to Rattle. We measured the compiled programs on a host CPU and in LiteSVM. For the four validator calculations, we also replayed the inputs against the pinned Bank and Leader modules.

[Rattle compiler](backend/README.md) · [Three-way sBPF results](backend/results/REPORT.md) · [Native measurements](results/NATIVE.md) · [Validator checks](validator/README.md) · [Solana compute units](sbf/RESULTS.md) · [Proofs](proof/README.md) · [Replay](REPLAY.md)

**One arithmetic helper accounted for much of the cost in the native Lean swap.** Replacing `mulDiv` with a checked 128-bit C implementation reduced median CPU time from 876.07 to 147.86 ns per input-fee swap, an 83% reduction. The same change had little effect on the wallet allowance calculation, which went from 58.42 to 58.96 ns. The effect depends on the operands and how often the operation calls the helper.

## Compile Rattle programs for Solana

The [experimental Solana backend](backend/README.md) takes Rattle's typed MIR through LLVM to produce a native sBPF v3 program. Our 18,104-byte ELF passed all 18,432 portable cases in LiteSVM. The [signed counter](backend/examples/counter.rt) demonstrates state updates. The [quote example](backend/examples/quote.rt) imports the AMM module and exposes only swaps.

After [setup](backend/README.md#setup), run these commands from the repository root.

```bash
./rattle-sbf doctor
./rattle-sbf build kernels.rt --emit-ir
./rattle-sbf test backend/examples/counter.rt backend/examples/counter.txt --stateful
```

This out-of-tree compiler supports a subset of Rattle with one writable account or a pair of equally sized signed accounts. It does not yet handle CPI or token transfers. Its translation is unverified. Keep experiments local.

## What we ported

| Original project | Decisions in this study |
|---|---|
| [Lean Solana client](https://github.com/Lean-Client/lean-Solana-client/tree/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana) | Rent transitions, compute budgets and fees, leader ranking, block admission |
| [Lean AMM v2](https://github.com/Lean-Client/lean-amm/tree/48b749137ba0381ee447b7d82057b6dbaf649bba/LeanAmmV2) | Swaps in both fee directions, liquidity deposits and withdrawals, dynamic fee schedules, vesting, vault coverage |
| [Lean Fair Launch](https://github.com/Lean-Client/lean-launch/tree/6336c53035839d27d588bab7361b10e0d1a5a0bf/LeanLaunch) | Wallet limits, pro-rata token claims and refunds, fresh Pump.fun curve purchases under pinned parameters |

Read the [Rattle code](kernels.rt), [native Lean code](lean/Main.lean) and [Python reference](vectors/oracle.py) side by side. The [protocol](PROTOCOL.md) defines each input, output and rejection. These extracted calculations leave account authorization, token movement, consensus and networking to their original systems.

## An input-fee swap from source to bytecode

The [second quote fixture](backend/examples/quote.txt#L2) uses reserves from the [recorded router test](vectors/test_oracle.py#L8-L22). Opcode 3 selects an input fee. All quantities below are integer base units. The two sides use different assets.

The [Rattle implementation](kernels.rt#L51-L81) first adds the virtual reserves, then rounds the fee up. The protocol portion is part of that total. Compounding is disabled in this fixture.

```text
effective input reserve    5,174,829,672 + 86,482,952,088 = 91,657,781,760
effective output reserve   943,541,840,472,176 + 0 = 943,541,840,472,176
total fee                  ceil(10,000,000 × 500,000 / 1,000,000,000) = 5,000
curve input                10,000,000 − 5,000 = 9,995,000
output                     floor(9,995,000 × 943,541,840,472,176
                                 / (91,657,781,760 + 9,995,000)) = 102,879,125,346
```

The curve uses effective reserves for pricing. The returned balances track real reserves. The six output words are the success flag, output amount, new input reserve, new output reserve, LP accrual and protocol accrual.

```text
[1, 102879125346, 5184824672, 943438961346830, 2500, 2500]
```

The [Lean implementation](lean/Main.lean#L68-L94) follows the same rounding rules. For a separate check, the [Python reference](vectors/oracle.py) computes the remaining effective reserve with a ceiling division.

### Inspect the generated program

```bash
./rattle-sbf test backend/examples/quote.rt backend/examples/quote.txt --module kernels.rt --emit-ir
./rattle-sbf inspect build/quote.so
```

| File | What to inspect |
|---|---|
| `build/quote.mir` | The binary, typed function bodies emitted by the Rattle frontend. [Format](backend/FORMAT.md) |
| `build/quote.ll` | The generated LLVM IR. Look for `udiv i128` in the widened arithmetic and the branch to `reject` when a guard fails. [Lowering](backend/lower.py) |
| `build/quote.so` | The linked sBPF v3 program loaded by the [local VM](backend/vm/README.md). |
| `build/quote.json` | The input and output widths, signer policy and digests of the source, module, intermediate files and ELF. |

The [quote entrypoint](backend/examples/quote.rt) accepts only opcodes 3 and 4. Its compute cost differs from the full 14-operation program used in the comparison. Both consume prepared reserve values, without discovery, token movement or a pool account write.

## Validator client

The [direct replay](validator/README.md) compiled 37 modules from the pinned client and exercised its actual Bank and Leader definitions. All **4,619 selected rows** agreed with the reference, including every timed validator row and 523 boundary cases. The native implementations independently matched the same expected bytes.

| Client decision | What it answers | Lean ns | Rattle ns |
|---|---|---:|---:|
| Rent transition | May an account keep this balance after its size changes? | 41.46 | 5.28 |
| Budget and fee | Which CU and data limits apply, and what fee is due? | 73.62 | 5.51 |
| Leader ranking | Given the signature counts, write set size and budget, what score does this transaction receive? | 48.03 | 7.26 |
| Block capacity | Would adding this transaction breach the block, allocation or busiest writable account limit? | 40.19 | 4.30 |

These timings use precomputed counts and already looked-up balances. The original client runs separately as a correctness check. A validator still has to decode messages, load accounts, validate signatures, schedule transactions and execute them. The next useful experiment would time those stages together on a fixed offline block trace. These numbers cannot predict transactions per second or slot latency.

## Native CPU results

![CPU nanoseconds per decision in compiled Lean, Lean with a wide C helper, and compiled Rattle](results/native.svg)

All three executables matched the independent reference on **18,432 rows**. The [fixtures](vectors/README.md) include 14,336 timed rows and 4,096 untimed cases, of which 2,209 reject. Full outputs are checked before timing. The timed batches check a checksum on every run.

* **Measurement.** Each point is the median child CPU time per decision over nine batches of 524,288 decisions on one logical CPU. Each batch reads and decodes 1,024 rows once, rotates them for 512 passes and writes one checksum. The processes include startup, dispatch and shutdown. Each batch repeatedly scans the same 1,024 rows. This experiment measures repeated computations with startup spread across the batch.
* **Representation.** Native Lean uses `UInt64` with `Nat` intermediates, records and `Option` results. Rattle uses fixed arrays and `u128` intermediates. The [Lean + C control](lean/wide/README.md) keeps the Lean driver and result representation. It replaces only `mulDiv`. On liquidity deposits the median fell from 1,472 to 125 ns. On wallet allowance it stayed near 59 ns.
* **Variation.** Rattle took less CPU in all 14 workloads in each of the three runs. The differences include data layout, allocation, runtime startup and generated code. The final six workloads never call the replaced helper. Variation between the two Lean builds there illustrates the noise in short workloads. For example, the budget calculation’s Lean interquartile range was 51–97 ns. Treat small differences cautiously.
* **Size.** Native Linux ELF sizes were 5,503,048 bytes for Lean, 5,502,648 for Lean + C and 71,856 for Rattle. Those sizes include different runtime and linking choices. Solana deployment sizes are measured separately.

[Final data and quartiles](results/NATIVE.md) · [All process samples](results/native.csv) · [Build and fixture hashes](results/run.json) · [Initial two-way run](results/pair/NATIVE.md) · [Control with default runtime settings](results/default-runtime/NATIVE.md)

## What can run on Solana?

There are three independent build paths. Lean uses **lean-svm** on the original protocol arithmetic. Solana’s **rustc** compiles the shared [kernels.rt](kernels.rt) file through a [Rust adapter](sbf/adapter.rs). The new **Rattle MIR** path uses Rattle’s own frontend and our [LLVM backend](backend/lower.py), with no Rust translation of the source. All three passed 1,840 paired LiteSVM cases including 552 expected rejections. The [comparison](backend/BENCHMARK.md) reuses the recorded Lean and Rust observations and runs the Rattle ELF on matching inputs. The paired and portable suites overlap.

| Isolated instruction | Lean via lean-svm | Shared source via rustc | Rattle MIR via LLVM |
|---|---:|---:|---:|
| Wallet allowance | 133 CU | 273 CU | 270 CU |
| Input-fee swap | 2,528 CU | 1,122 CU | 1,143 CU |
| Output-fee swap | 2,047 CU | 1,111 CU | 1,142 CU |
| Add liquidity | 4,456 CU | 1,855 CU | 1,825 CU |
| Vault coverage | 71 CU | 131 CU | 142 CU |
| Complete test program size | 13,576 bytes | 14,392 bytes | 18,104 bytes |

Each median uses 64 successful inputs per operation. Rattle used fewer median CU than Lean on six of ten comparable operations and fewer than the shared Rust path on three. Among all three paths, the lowest median came from Lean on four operations, Rust on four and Rattle on two. The Rattle ELF checks strict arithmetic and includes all four validator operations in addition to the ten economic calculations. The other programs include ten operations. All figures include the entry wrapper and exclude token transfers and cross-program calls.

[Three-way results and ranges](backend/results/REPORT.md) · [Raw VM comparison](backend/results/comparison.tsv) · [Rattle replay](backend/BENCHMARK.md) · [Lean and Rust replay](sbf/README.md)

## What is proved?

[Lean and AnTT](proof/README.md) independently check **19 matching arithmetic statements**. One example shows why two pro-rata receipts splitting a positive raise can leave at most one base unit undistributed when each share rounds down. Others cover the swap product, fee conservation, vault liabilities and block admission.

The proofs apply to standalone mathematical models. Connecting them to the executable code, its machine arithmetic and compiler output remains open. The CPU experiment used an [unofficial compiler build](REPLAY.md#compiler-provenance) with `--unproved` inside a restricted container. No application-level Rattle verification or on-chain safety claim follows from this benchmark.

## Reproduce it

The [Solana backend guide](backend/README.md) covers the compiler and VM. The [CPU replay guide](REPLAY.md) lists the exact toolchains, compiler provenance, hashes and commands. Once dependencies are available, every experiment runs offline without a wallet or cluster connection. To regenerate the native chart from the published data alone, run `python3 -B tools/summarize.py results`.

The implementations adapt the pinned rules linked above for this benchmark. Source notices include the [validator MIT license](notices/validator-MIT.txt) and the [Lean AMM license](notices/lean-amm-LICENSE.txt) and [notice](notices/lean-amm-NOTICE.txt).
