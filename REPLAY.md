# Reproduce the measurements

All measurements run offline once the tools are installed. Use a disposable x86-64 Linux environment with AVX2. No validator, RPC endpoint, credentials or live cluster are required. Use a non-root account. Run commands from the study root.

## Compiler provenance

* Native Lean uses the elan toolchain `leanprover/lean4:v4.36.0`. The [build](lean/build.sh) emits C and invokes `leanc -O3`. The [control](lean/wide/) adds a single foreign binding for checked wide multiplication and division, compiled with the same flags.
* Rattle uses [Anthropic revision 3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle). Prefer the upstream [source bootstrap](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) for independent replication. Point `RATTLE_ROOT` at that revision’s `rattle/` directory containing `library/` and `RATTLE_BIN` at the compiler.
* The measured compiler came from the **unofficial** [Decryptu build-3237c1496 snapshot](https://github.com/Decryptu/rattle-prebuilt/releases/tag/build-3237c1496). We used the compiler executable only, with the library from the Anthropic revision. The snapshot saves bootstrapping time and introduces a separate trust assumption. These hashes identify our inputs. They provide no independent assurance of the compiler’s provenance.
* The [Rattle build](tools/build-rattle.sh) uses `-O3 --unproved`. [Upstream warns](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-without-proofs) that this mode skips all proofs and even safe code can corrupt memory. The compiler and its output run inside separate [restricted Docker containers](tools/container.sh) with no network, no added privileges, a read-only filesystem, bounded tmpfs and read-only file mounts. Use this setup only for experiments on the supplied fixtures. Never execute either binary directly on a trusted host.
* The native harness uses Python 3.12.3, GCC 13.3.0 with static libc development files, Docker, GNU core utilities and Bash. The container image for this run was Debian bookworm-slim, manifest `debian@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e`. The local image ID is in [run.json](results/run.json). The scripts never pull an image.

| Input | SHA-256 |
|---|---|
| Anthropic source archive from codeload at the full revision above | `4e5d430bc3da0ac290af65d97899923e08cb2941e95258d198666c8b752446f0` |
| Community archive, `rattle-bootstrapped.tar.zst` | `90d6f508b55c08c34d7ed2f948891975eb593b5cfc6d047a7a9200d4191fb03c` |
| Compiler from `rattle/rattle/build/rattle` within that archive | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |

## Native run

Use a local Docker image and an already installed toolchain. For a locally bootstrapped compiler, set `RATTLE_SHA256` to the independently checked digest of that build. A compiler with a different digest constitutes a separate replication.

```bash
export RATTLE_ROOT=/absolute/path/to/anthropics-rattle/rattle
export RATTLE_BIN="$RATTLE_ROOT/build/rattle"
export LEAN_NUM_THREADS=4
export BENCH_IMAGE=debian:bookworm-slim
# Set this pin if using the measured snapshot
export RATTLE_SHA256=f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0
python3 -B vectors/test_oracle.py
python3 -B vectors/generate.py
./lean/build.sh
./lean/wide/build.sh
./tools/build-rattle.sh
WITH_WIDE=1 ./tools/bench.sh --out build/measurements
python3 -B tools/summarize.py build/measurements
```

Inspect `build/measurements/NATIVE.md`, `run.json`, `native.csv` and `native.svg`. Compare the vector and source hashes, compiler hash and binary sizes. Rebuilding in a different environment may change ELF hashes. CPU times vary. Omit the control build and `WITH_WIDE=1` for two engines only. For a smoke test, add `--rounds 1 --passes 8` to the benchmark. Use `BENCH_CPU` to select an allowed logical CPU. The default is the highest CPU in the process affinity mask.

The [driver](tools/bench.py) checks all six output words of every [fixture](vectors/README.md) before timing. Then it checks seven-pass checksums, warms each workload and build once, and shuffles workload order using seed 2117. The build order rotates and the short and long batches alternate order. One long batch processes the same 1,024 rows for 512 passes in cyclic order. The data are deliberately hot. [The runner](tools/runner.c) forks a fresh child for each sample in a persistent, single-CPU container. Input preparation and result comparisons are outside child time. Reading, decoding, allocation, dispatch, the checksum and shutdown are inside. Every timed checksum must match. No samples are discarded.

The [two-engine run](results/pair/NATIVE.md) used the harness at [a1256a9](https://github.com/Lean-Client/lean-rattle/tree/a1256a9). The [first controlled run](results/default-runtime/NATIVE.md) used [56c6860](https://github.com/Lean-Client/lean-rattle/tree/56c6860). Both used the default Lean runtime thread setting inside the single-CPU container. Some four-pass samples took longer than their paired long samples. The final harness sets `LEAN_NUM_THREADS=1` inside that container. Use long-batch medians as the primary statistic. Subtracting two independent process startups can produce noisy or negative estimates.

## Independent checks

* [Validator replay](validator/README.md) compiles the actual pinned client definitions and checks selected cases offline.
* [Proof replay](proof/README.md) uses Lean and a separate AnTT compiler built from the same Anthropic source revision. The measured AnTT build used the pinned nightly-2026-08-15 Rust toolchain and `CARGO_PROFILE_RELEASE_LTO=off CARGO_PROFILE_RELEASE_CODEGEN_UNITS=8 cargo build --release --locked -j2 -p antt` from the upstream `antt/` subdirectory.
* [Rattle sBPF replay](backend/BENCHMARK.md) uses the new [MIR backend](backend/README.md) and its independent VM runner.
* [Lean and Rust replay](sbf/README.md) uses lean-svm, Solana platform-tools and LiteSVM. The generated `sbf/build/results.tsv` can also be compared to the [published rows](results/sbf.tsv) with `cmp sbf/build/results.tsv results/sbf.tsv`.

To check the stored source hashes, fixture hashes, all three native reports and Solana medians using only Python, run the following at the published revision. This checks consistency of the stored data. Re-executing the programs requires the corresponding toolchains.

```bash
python3 -B vectors/generate.py
python3 -B tools/check-report.py
```

Regenerate the published charts and tables without executing either language’s binaries by running `python3 -B tools/summarize.py results`. The script only reads the local CSV and JSON and writes the corresponding Markdown and SVG files.
