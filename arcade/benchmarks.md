[Play the game](README.md) · [Home](../README.md)

# Guess the compute cost

Four guesses. One point each. Pick an answer before you open the reveal.

Solana counts work in **compute units (CU)**. We ran the same inputs through three builds in LiteSVM, a local Solana simulator. Lower numbers mean less compute for that instruction.

## 1. How far apart are the two Rattle swap medians?

**1 CU** · **11 CU** · **481 CU**

<details>
<summary>Reveal the answer</summary>

**1 CU.** The input-fee swap used 1,143 CU at the median and the output-fee swap used 1,142. The other two choices are the gaps for Rust (11) and Lean (481). Both Rattle paths use the [same swap function](../kernels.rt#L51-L80). Each direction had its own batch of inputs, so the gap alone cannot tell us the cost of moving the fee.

</details>

## 2. In Rattle, how much compute does adding liquidity take compared with removing it?

**0.50×** · **1.00×** · **1.94×**

<details>
<summary>Reveal the answer</summary>

**1.94×.** The medians were 1,825 and 939 CU. [Adding liquidity](../kernels.rt#L83-L108) works out how many shares each side can cover, picks the smaller number, then calculates both deposits. Removing liquidity starts with a known share count.

</details>

## 3. Lean’s fee schedule had a median of 229 CU. How high did one sample go?

**2× the median** · **20×** · **74×**

<details>
<summary>Reveal the answer</summary>

**About 74×.** `sample-28` took 16,940 CU. The [fee schedule](../kernels.rt#L131-L160) mixes fixed, linear and exponential rules. The exponential rule loops over the bits of the period count and rounds after each multiplication. A single median hides that spread.

</details>

## 4. Which build used the fewest CU most often across all 640 matchups?

**Lean** · **Rust** · **Rattle**

<details>
<summary>Reveal the answer</summary>

**Rust**, with 267 wins. Each input gets one vote. Lean **245** · Rust **267** · Rattle **128**. The ten operations get equal weight here. A different mix could change the order.

</details>

## The scorecard

Median CU for 64 successful samples per operation. **Bold** marks the lowest median in each row.

| Operation | Lean | Rust | Rattle |
|---|---:|---:|---:|
| Wallet allowance | **133** | 273 | 270 |
| Receipt claim | 2,140 | **893.5** | 895.5 |
| Input-fee swap | 2,528 | **1,122** | 1,143 |
| Output-fee swap | 2,047 | **1,111** | 1,142 |
| Add liquidity | 4,456 | 1,855 | **1,825** |
| Remove liquidity | 2,117 | 944 | **939** |
| Pump purchase | 4,267 | **1,896** | 1,930.5 |
| Fee schedule | **229** | 365 | 419 |
| Vesting | **88** | 151 | 168 |
| Vault coverage | **71** | 131 | 142 |

## Reading the results

Lean used lean-svm. Rust and Rattle started with [the same source](../kernels.rt). Rust used Solana’s rustc. Rattle used its own frontend and an experimental LLVM backend. The Rattle build handles 14 operations and includes extra runtime checks. The other two handle 10, so dispatch and validation also affect the totals.

These measurements cover isolated calculations, including reading inputs and writing results. For a compute budget, check the [observed ranges](../backend/results/REPORT.md) and test the inputs you expect to use.

[Raw measurements](../backend/results/comparison.tsv) · [Lean source](../sbf/Pair.lean) · [Rust adapter](../sbf/adapter.rs) · [Replay the benchmark](../backend/BENCHMARK.md)
