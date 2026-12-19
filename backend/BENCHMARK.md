# Replaying the Rattle program in LiteSVM

Use this check for the full 14-operation program built from Rattle MIR through the experimental LLVM backend. The program must implement the [10-input, 6-output ABI](ABI.md) with one writable result account and no additional signer. A different program such as the introductory arithmetic example needs its own fixture file.

## Run offline

Start from the repository root with the built ELF, Python 3.12 and the [host runner dependencies](vm/README.md) already cached. Set `program` to your local ELF path. The runner builds the host utility with Cargo in locked offline mode and one build job. Both suites run serially.

```sh
program=build/kernels.so
nice -n 19 python3 -B vectors/generate.py
nice -n 19 python3 -B backend/replay.py "$program" build/backend-replay
cat build/backend-replay/REPORT.md
```

[replay.py](replay.py) writes results after both suites pass. Use a fresh output directory to distinguish a new run from earlier results. Preserve `comparison.tsv` and `REPORT.md` for review. The larger `full.tsv` is a local diagnostic file. The report records byte sizes and SHA-256 digests of the ELF and both tables. It omits machine paths and timestamps.

## Reproduce the chart

The [compute unit chart](results/compute.svg) uses the median of 64 matched successful samples per instruction from the [published comparison](results/comparison.tsv). Run `python3 -B backend/chart.py --check` from the repository root to verify the figure against the table. Omit `--check` to regenerate it. The script uses the Python standard library.

## Evidence

| Suite | Source of truth | Output |
|---|---|---|
| 1,840 matched cases | [Paired instructions](../sbf/cases.py) and [previous measurements](../results/sbf.tsv) | `comparison.tsv` with Lean, shared-source Rust and Rattle CU |
| 18,432 portable cases | [Generated vectors](../vectors/) with input and output digests from [run.json](../results/run.json) | `full.tsv` with Rattle CU and a unique label for each case |

The comparison first regenerates the paired fixture stream in a separate Python process. Both its digest and the baseline table digest must agree with [the recorded sBPF run](../sbf/RESULTS.md). The replay also checks row order, operation, label and expected disposition. It executes only the new Rattle ELF. To regenerate the two earlier programs and repeat their measurements, follow the [paired harness instructions](../sbf/README.md).

The portable suite uses the 14 numbered batches in ascending order followed by the 4,096 mixed edge cases. A label such as `03-0001` means the first row of `03.bin`. The first paired sample for each shared operation is also the first record of the corresponding numbered batch. All 640 common samples must agree across the two runs. Additional boundary inputs may overlap. Do not sum the suite sizes as a count of distinct inputs.

The [VM harness](vm/src/main.rs) uses a local simulator with disposable accounts and no RPC connection. Each fixture runs three times on fresh copies of the starting state. A successful instruction must write all six expected words. An expected arithmetic rejection must return custom error 2 and preserve the original result account. The runner also tests seven malformed account or instruction layouts, expecting custom error 1 and rollback. Every repetition must consume the same compute units. A dash in a table means a rejected case whose CU is omitted.

## Interpreting compute units

Each of the ten paired operation summaries uses its 64 seeded successful samples. The report gives the median and the observed minimum–maximum across those samples. Repetitions check determinism and contribute no extra observations. The validator calculations use the first 64 records of their own numbered batches and appear separately because the earlier images omit them.

The Rattle program dispatches fourteen operations and performs additional runtime checks. The other two dispatch ten. All three totals include their respective input, dispatch and output code. The Rust column comes from compiling the shared source through Solana's Rust toolchain. The Rattle column comes from the custom translation of Rattle's binary MIR to LLVM.

These are host-simulated costs for isolated Solana instructions. They provide no direct measurement of live validator performance, end-to-end swaps, token transfers or deployment costs. Finite agreement does not prove that the translation preserves every program or carries a source proof through to the ELF.
