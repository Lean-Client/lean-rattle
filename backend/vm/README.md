# Local LiteSVM fixture runner

From the repository root, run

```sh
backend/vm/run.sh build/program.so 10 6 < build/cases.txt > build/results.tsv
```

The positional counts are input and output lengths in u64 words, each from 1 through 64. Use `--signer` when the [wrapper](../ABI.md) requires the result account to sign. The payer and result keys are ephemeral. All execution and balances stay inside the local simulator.

Each nonblank fixture line contains a whitespace-free label, the input words, then the expected output words. Words are unsigned decimal integers. A nonzero first output word means success. An all-zero expected output requests an instruction error with custom code 2 and complete rollback. Other zero-status rows are malformed. The first input word appears as `op` in the TSV and may have any u64 value.

Every fixture runs three times from an unchanged VM snapshot. The runner checks deterministic compute units, all output bytes, account length and metadata, and rejection rollback. It also requires custom error 1 for missing, duplicated, read-only or wrong-owner accounts, both short and long instructions, a short output account, and a missing signature if required. The TSV columns are `op`, `case`, `accepted` and `cu`. Rejections use a dash for CU. Only use the output after a zero exit code.

The shell script runs a single-job offline Cargo build pinned by [Cargo.lock](Cargo.lock), with the same cached dependencies and target directory as the paired study. The recorded environment used Rust and Cargo 1.97.1 and LiteSVM 0.18.2. The Rust host executes the supplied ELF locally. No RPC or wallet files are required.

## Stateful fixtures

For the signed [counter example](../examples/counter.rt), use the locally built ELF.

```sh
backend/vm/run.sh build/counter.so 2 2 --signer --stateful < backend/examples/counter.txt
```

Stateful mode requires `--signer`. Insert the previous account contents between the input and expected output words. With N inputs and M outputs a line contains one label, N input words, M prior words and M expected words. For example, `advance 7 5 1 7 1 12` starts from version 1 and count 7, checks that count and adds 5. Each fixture seeds a fresh account independently. The three signed attempts must either store the exact expected state or reject with code 2 while preserving the original bytes and metadata. An additional unsigned attempt with the same input and prior state must fail with code 1, also preserving the account.

## Two signed accounts

The [arcade example](../examples/arcade.rt) assigns each player a separate writable, program-owned account. Both players sign the update.

```sh
backend/vm/run.sh build/arcade.so 3 4 --signer --stateful --accounts 2 < backend/examples/arcade.txt
```

M is the total output width across the two accounts and must be even. The first M/2 prior words seed the first account, followed by M/2 words for the second account. Expected outputs use the same order. In `co-op 7 5 3 1 7 1 5 1 4 1 8` the players start with states `[1, 7]` and `[1, 5]`. The three instruction words request a gift of three points. The expected states are `[1, 4]` and `[1, 8]`.

Success requires both output halves to start with a nonzero word. Use M zeros to expect rejection with code 2. Every attempt checks both accounts, including exact rollback after rejection. The harness also retries each row twice, omitting each player's signature in turn. Each omission must return code 1 and preserve both accounts. The separate layout checks include passing the same account twice and changing the owner, length or writability of either account.
