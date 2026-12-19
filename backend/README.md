# Rattle to Solana

`rattle-sbf` is an experimental, out-of-tree compiler for a subset of Rattle. It produces a Solana **sBPF v3 ELF** directly from Rattle's typed intermediate representation. The [full example](../kernels.rt) implements all 14 decisions in this study. Its 18,104-byte program passed the [local LiteSVM replay](results/REPORT.md).

[Setup](#setup) · [Signed counter](#signed-counter) · [Client](#client) · [Limits](#supported-programs) · [Compute units](results/REPORT.md) · [Raw data](results/comparison.tsv) · [Build manifest](results/kernels.json)

## How the build works

```text
.rt source → Rattle interface + mir → packed MIR → LLVM IR → sBPF v3 object → linked .so → LiteSVM
```

1. The [frontend](frontend.sh) invokes Rattle's own interface and MIR steps inside a restricted Docker container. Only explicitly selected source files, the compiler and the library are mounted read-only.
2. The [envelope reader](envelope.py) checks the compiler format, checksums and item IDs. [The decoder](mir.py) parses typed functions, storage scopes, operands and structured control flow. See [the format](FORMAT.md).
3. [The backend](lower.py) follows direct calls from the entry function, emits LLVM IR, and adds checks for bounds, strict arithmetic, narrowing, shifts and division. A failing helper propagates rejection back to the entrypoint. [The Solana wrapper](abi.py) validates account metadata and lengths and stages the result before writing it.
4. Solana's Clang reads LLVM IR with `-x ir`. [LLD](link/README.md) links the program against precompiled integer helpers in platform-tools’ `compiler_builtins` archive. The crate never passes through a Rust or C frontend. Rust is used separately for the [local VM test harness](vm/README.md).
5. Each build writes a `.so` and a sibling `.json` containing the ABI, signer requirement, entry name, source and module hashes, compiler and runtime digests, intermediate hashes, ELF size and hash. `--emit-ir` preserves the binary `.mir` and readable `.ll`.

## Setup

Use a disposable Linux x86-64 environment with AVX2, Python 3.11 or newer, Bash, Docker and GNU utilities. The frontend is capped at two CPUs and 8 GiB. Use a non-root user with Docker access. Set these paths to existing installations.

```bash
export RATTLE_ROOT=/absolute/path/to/anthropics-rattle/rattle
export RATTLE_BIN="$RATTLE_ROOT/build/rattle"
export PLATFORM_TOOLS="$HOME/.cache/solana/v1.57/platform-tools"
export BENCH_IMAGE=debian:bookworm-slim
./rattle-sbf doctor
```

- Use [Anthropic revision 3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle) with its `library/` tree intact, including symlinks. [The provenance guide](../REPLAY.md#compiler-provenance) gives source, bootstrap and snapshot details. The default compiler hash pins the **unofficial** community snapshot used for the experiment. For a trusted independent bootstrap, set `RATTLE_SHA256` to its verified digest. Changed compiler formats are rejected.
- Preload the [specified Docker image](../REPLAY.md#compiler-provenance) and install Solana platform-tools v1.57 with LLVM 22, LLD and the bundled sbpfv3 Rust sysroot. Check the compiler digest independently. Never run an untrusted compiler on your host.
- For local simulation use host Cargo and the [locked VM dependencies](vm/Cargo.lock). Our run used Rust 1.97.1. If the cache is empty, prepare it once in a networked build environment with `cargo fetch --locked --manifest-path backend/vm/Cargo.toml`. The driver and tests run offline. Node.js 22 or newer runs the client tests without npm packages.
- The scripts do not install dependencies, submit transactions or require RPC or wallet configuration. Only run them on reviewed source in a development environment. The host decoder, LLVM and LiteSVM are outside the compiler container.

## Signed counter

[The complete program](examples/counter.rt) accepts two instruction words, the expected count and an increment. It reads a program-owned account that must itself sign. A fresh account contains two zero words. An update from seven by five returns `[1, 12]`. A stale count or addition beyond u64 rejects without modifying the account.

```bash
./rattle-sbf test backend/examples/counter.rt backend/examples/counter.txt --stateful
./rattle-sbf inspect build/counter.so
```

The test command builds the program and checks each row three times in LiteSVM. It checks rollback, missing signatures, malformed inputs and deterministic CU. Only successful test runs publish the requested output files. A failed build can leave a previous successful artifact in place. Check the command exit status.

## Two players, one update

[Play Pass the Points](../arcade/README.md) on GitHub, or run the [program](examples/arcade.rt) locally. It updates two equally sized, writable, program-owned accounts. Both accounts must sign. `--accounts 2` enables signed state mode automatically.

```bash
./rattle-sbf test backend/examples/arcade.rt backend/examples/arcade.txt --accounts 2
./rattle-sbf test backend/examples/arcade.rt arcade/moves.txt --accounts 2 --emit-ir
```

The state array contains the two snapshots in account order. The first two words belong to the sender and the next two to the recipient. Every account has its own status word. If either new status is zero, the instruction rejects both writes. The [split-status regression](tests/split.rt) tries returning a successful update for only one player at a time.

In the first fixture, the instruction `[7, 5, 3]` means the players expect seven points and five points, and the sender wants to pass three. The snapshots change from `[1, 7, 1, 5]` to `[1, 4, 1, 8]`. Replaying the same instruction against that new state fails because the expected scores no longer match. A score can recur, so this check alone provides no unique transaction sequence.

## Build your own program

Start with a single fixed-width instruction. This example returns a success word and the smaller of two amounts.

```rust
pub fn run(v: [u64; 2]) -> [u64; 2] {
    let smaller = if v[0] < v[1] { v[0] } else { v[1] };
    [1, smaller]
}
```

Save it as `smaller.rt` and run the following from the study root.

```bash
./rattle-sbf check smaller.rt
printf 'smaller 42 15 1 15\n' | ./rattle-sbf test smaller.rt -
./rattle-sbf build smaller.rt --emit-ir -o build/smaller.so
```

`check` typechecks the source and lowers it to IR. `build` also invokes the linker and checks the ELF layout. `inspect` checks static ELF structure, size and digest. The VM is the execution check. Each fixture line has a label, the instruction words, optional prior state, and expected output. Use decimal unsigned integers. Expected all-zero output requests a rejected instruction.

| Option | Effect |
|---|---|
| `--entry path` | Choose a function relative to the crate, default `run` |
| `--module file.rt` | Supply a sibling module by filename. Repeat for each dependency. Up to 32 source files and 1 MiB total |
| `--signer` | Require the writable result account to sign |
| `--stateful` | Require signing and pass a snapshot of the existing account as a second argument |
| `--accounts 2` | Use two equally sized signed accounts with a single concatenated snapshot and result |
| `--emit-ir` | Keep both intermediate representations next to the requested output |
| `-o file.so` | Set the output path, default `build/<source stem>.so` |

### More examples

```bash
# A quote-only program importing the existing AMM module
./rattle-sbf test backend/examples/quote.rt backend/examples/quote.txt --module kernels.rt

# Audit the generated IR for all 14 study calculations
./rattle-sbf build kernels.rt --emit-ir
python3 -B vectors/generate.py
python3 -B backend/replay.py build/kernels.so build/backend-replay

# Full serial replay with the published hashes, client tests and all examples
nice -n 19 ./backend/test.sh
```

The [quote fixtures](examples/quote.txt) use the same captured reserves and amounts as the [router reference checks](../vectors/test_oracle.py). The suite also covers [overflow and division](examples/arithmetic.rt), [mixed-width shifts](examples/bits.rt) and [mutable arrays and loops](examples/array.rt). See the [benchmark method](BENCHMARK.md) and [recorded results](results/REPORT.md).

## Client

The [JavaScript helper](client.mjs) accepts the build manifest and an application-provided web3.js instruction constructor. Amounts are `bigint` throughout. With a trusted counter manifest and two public keys, an application can construct the instruction locally.

```js
import { buildInstruction, decodeResult } from './backend/client.mjs'

const ix = buildInstruction(manifest, {
  TransactionInstruction, programId, resultAccount, args: [7n, 5n]
})
const [version, count] = decodeResult(manifest, accountData)
```

For the arcade program use the two keys in sender-first order. The manifest specifies both signer flags. The client checks each account length separately when reading the results.

```js
import { decodeResultAccounts } from './backend/client.mjs'

const pass = buildInstruction(arcadeManifest, {
  TransactionInstruction, programId,
  resultAccounts: [sender, recipient], args: [7n, 5n, 3n]
})
const scores = decodeResultAccounts(arcadeManifest, [senderData, recipientData])
```

The helper does no signing, RPC requests or program identity verification. Confirm the intended program ID, deployed bytes, account ownership and application semantics separately.

## Supported programs

The [instruction ABI](ABI.md) accepts one or two writable, non-executable accounts owned by the invoked program. Two accounts must be distinct, equally sized and signed. Instruction and combined output widths are each 1–64 little-endian u64 words. Each output account’s first word must be nonzero for success. Malformed layouts return `Custom(1)`. Rejected computations return `Custom(2)`. The default mode permits any caller to overwrite a matching scratch account. Use `--stateful` for the signed counter example.

Supported MIR includes monomorphic direct functions, booleans, unsigned 8/16/32/64/128-bit integers, 64-bit indices, flat fixed arrays, locals, conditionals, integer switches, blocks, loops and early exits. Explicit wrapping and saturating addition, subtraction and multiplication are separate from ordinary checked arithmetic. Array addresses must be rooted in local storage. The backend rejects unsupported MIR constructs. Unsupported features include signed and floating-point computation, arbitrary pointers, named structs, trait calls, recursion, allocation and general standard-library code.

The current ABI does not provide arbitrary account layouts, PDAs, account creation, token transfers, syscalls or CPI. This makes it useful for pure calculations and small signed state transitions. A production AMM needs additional account handling and an independent security review. Instruction costs, stack use and loop bounds remain program-specific.

## Verification boundary

This experimental compiler uses Rattle's per-crate `mir` step. The frontend does no proof discharge here. The Rattle x86 backend theorem and the [separate arithmetic models](../proof/README.md) give no correctness guarantee for this translation, LLVM, linked helpers or deployed Solana bytecode. The measurements were made offline. No program was deployed and no user funds were involved.

The binary reader and identifier logic follow Anthropic’s pinned [Rattle compiler](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler), copyright 2026 Anthropic PBC. See the upstream [license](../notices/rattle-LICENSE.txt) and [notices](../notices/rattle-NOTICE.txt). This project is independent of upstream Rattle.
