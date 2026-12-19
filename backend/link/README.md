# LLVM IR to Solana sBPF v3

From the repository root, run the linker on a single trusted LLVM IR module.

```sh
backend/link/build.sh build/program.ll build/program.so
```

Set `PLATFORM_TOOLS` to an existing Solana platform-tools v1.57 directory if it differs from `$HOME/.cache/solana/v1.57/platform-tools`. Linux with Bash, Python 3 and standard GNU utilities is assumed. This step makes no downloads.

The input needs an external `define i64 @entrypoint(ptr %input)`. Use the following target settings.

```llvm
target datalayout = "e-m:e-p:64:64-i64:64-n32:64-S128"
target triple = "sbf"
```

Solana's Clang 22 reads the IR directly with `-x ir`. It optimizes at `-O3` and emits sBPF for CPU v3 with static syscalls. LLD links the object with the precompiled sbpfv3 `compiler_builtins` archive in the Solana Rust sysroot. LLVM's widened multiplication and unsigned division use helpers such as `__multi3` and `__udivti3`. This is a runtime dependency. Neither the C nor Rust frontend translates the program.

Keep fixed-size allocations in the first block of a function. The backend lacks dynamic stack allocation. Limit non-inlined calls to five argument registers, guard division by zero, and handle overflow and invalid shifts before issuing LLVM operations. No runtime checks are added here to repair undefined IR behavior.

The [linker script](sbf-v3.ld) assigns separate read-only data and executable segments at addresses 0 and 2³². [Structural checks](check.py) verify the ELF header, entrypoint, segment permissions and absence of dynamic relocations before replacing the output file. Execution and correctness require separate tests.

## Independent smoke test

```sh
backend/link/smoke.sh
```

This composes [handwritten LLVM IR](smoke.ll) with the [fixed-width Solana wrapper](../ABI.md) and runs the [local LiteSVM harness](../vm/README.md). Ten Python-oracle cases include a full-width product, zero denominator and quotient overflow. Both signer modes and malformed envelopes are checked. The test isolates LLVM code generation and linking from the Rattle frontend and MIR translator.
