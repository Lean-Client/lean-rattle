# Solana instruction comparison

[Native Rattle follow-up](../backend/README.md) · [Three-way results](../backend/results/REPORT.md) · [Measured results](RESULTS.md) · [Operation definitions](../PROTOCOL.md)

Can the same ten economic decisions execute on a local Solana VM? Both programs run in LiteSVM. The Lean path compiles original arithmetic with lean-svm. The second path compiles the Rust-compatible portions of [kernels.rt](../kernels.rt) with **Solana’s Rust compiler**. This experiment gives no native Rattle sBPF result. It measures the cost of these two specific implementations, including their wrappers.

The input-fee swap took a median 2,528 CU on Lean and 1,122 CU on the Rust path. Wallet allowance took 133 and 273 CU respectively. A single ratio would obscure the differences. The fee schedule is especially sensitive to the configured mode. In this sample the Lean median was 229 CU but the maximum reached 16,940 CU.

## Offline replay

Use an existing Linux environment with the following inputs.

* A [lean-launch checkout](https://github.com/Lean-Client/lean-launch/tree/6336c53035839d27d588bab7361b10e0d1a5a0bf) and a [lean-amm checkout](https://github.com/Lean-Client/lean-amm/tree/48b749137ba0381ee447b7d82057b6dbaf649bba) containing the pinned Git objects. No branch change is required. The script extracts the specified modules into the ignored build directory.
* Lean 4.36.0 and the built dependencies of that lean-launch revision, [lean-solana-kit](https://github.com/Lean-Client/lean-solana-kit/tree/490190a5da8e195a93a172203863c15a6e5abf7f) and [lean-svm](https://github.com/aeyakovenko/lean-svm/tree/0b534f9df7dbb53c39579a1c89f827b26ae20e42), including the lean-svm executable. The script checks both dependency revisions. Set `LEAN_PACKAGES` if their parent directory differs from `$LEAN_LAUNCH/.lake/packages`.
* Solana platform-tools v1.57 with the bundled sbpfv3-solana-solana sysroot and rustc 1.95.0-dev (`ae660768a`). Set `PLATFORM_TOOLS` if the installation differs from the path in [compile-rust.sh](compile-rust.sh).
* Host Rust and Cargo 1.97.1 with the crates in [runner/Cargo.lock](runner/Cargo.lock) already cached, including LiteSVM 0.18.2. Python 3.12.3 was used for the fixtures and summary.

From the study root, with the checkouts in sibling directories, run

```sh
export LEAN_LAUNCH="$(realpath ../lean-launch)"
export LEAN_AMM="$(realpath ../lean-amm)"
./sbf/replay.sh
```

The script runs serially, limits Lean to four threads and uses Cargo's locked offline mode. It compares the generated report, hashes and CU figures with the recorded snapshot. Examine `sbf/build/cases.txt` for labeled inputs and expected outputs and `sbf/build/results.tsv` for each transaction's outcome and CU count. Neither private credentials nor a cluster connection are required.

## What each instruction does

Each instruction receives ten little-endian u64 words (80 bytes) and one writable, program-owned 48-byte result account. Both entry points check the account count, nonduplicate marker, writability, data length, payload length and owner. They use Solana's aligned loader layout with a fixed account size. Successful instructions write six u64 words including a leading one. Rejections become transaction errors, leaving the account unchanged. The arithmetic error codes can differ between implementations.

* [Pair.lean](Pair.lean) uses the original cap basis and integer math, receipt shares, both swap paths, liquidity addition and removal, Pump purchase and gross limit, fee schedule and vesting. It builds minimal scratch records for the receipt and purchase functions. Coverage uses the same checked additions as the production vault check, returning surplus from raw inputs. Wrapper checks enforce the portable kernel input limits.
* [adapter.rs](adapter.rs) includes the shared file directly. Its dedicated dispatch calls only operations 1–10, excluding the validator functions. It reads and writes words explicitly and converts the zero status to an instruction error. The compiler uses a single codegen unit, optimization level 3, fat LTO and no standard library.
* [cases.py](cases.py) uses the same [generator](../vectors/generate.py) and [integer oracle](../vectors/oracle.py) as the native study. For each opcode it draws 64 successful samples with seed `0x4c45414e + opcode`, then checks every generated boundary case separately. Inputs are synthetic and may repeat. The reported medians exclude boundary cases.
* [The runner](runner/src/main.rs) submits each signed transaction to two local VM snapshots with the same program address, ephemeral fee payer and output account. It resets state for three runs per case per image, compares the full output against the oracle, checks rollback on rejection, and requires deterministic CU on success. It checks malformed layouts separately. No private keys are loaded or saved.

These tests establish finite agreement for isolated instructions. They do not prove equivalence, carry proofs across compilers, or measure whole protocol transactions. No token movement, cross-program invocation, pool authorization, account discovery, live transaction or deployed binary is part of the test. The fixed-layout entry points are benchmark fixtures only.
