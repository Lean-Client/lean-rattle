# Rattle MIR to Solana replay

The Rattle ELF matched the oracle on all 18,432 portable cases, including 16,223 successes and 2,209 expected rejections. It also matched the 1,840 paired cases (1,288 successes and 552 expected rejections). These suites overlap.

LiteSVM ran each case three times from the same initial state. The runner required identical compute units (CU), exact output bytes and account metadata, rollback on rejection and seven additional malformed input checks per suite.

## Matched instructions

Each cell shows the median CU and observed minimum–maximum for 64 seeded successful samples. Boundary cases and repeated executions do not increase the sample count. Lean and shared-source Rust figures come from the recorded paired run. This replay executes the Rattle ELF only.

| Operation | Lean | Shared .rt via Rust | Rattle MIR via LLVM |
|---|---:|---:|---:|
| 1. Wallet allowance | 133 (90–134) | 273 (272–273) | 270 (268–271) |
| 2. Receipt claim | 2,140 (1,120–2,140) | 893.5 (649–943) | 895.5 (651–945) |
| 3. Input-fee swap | 2,528 (1,544–3,516) | 1,122 (1,079–1,169) | 1,143 (1,100–1,190) |
| 4. Output-fee swap | 2,047 (1,553–3,525) | 1,111 (1,071–1,162) | 1,142 (1,102–1,193) |
| 5. Add liquidity | 4,456 (2,442–4,457) | 1,855 (1,165–1,858) | 1,825 (1,145–1,828) |
| 6. Remove liquidity | 2,117 (2,117–2,117) | 944 (941–945) | 939 (936–940) |
| 7. Pump purchase | 4,267 (1,398–4,272) | 1,896 (1,829–1,898) | 1,930.5 (1,861–1,934) |
| 8. Fee schedule | 229 (166–16,940) | 365 (284–8,851) | 419 (295–8,921) |
| 9. Vesting | 88 (88–89) | 151 (151–152) | 168 (168–169) |
| 10. Vault coverage | 71 (71–71) | 131 (131–131) | 142 (142–142) |

## Validator calculations

The Rattle ELF also implements four validator calculations. These cells use the first 64 successful records of each numbered batch. They measure isolated instructions inside the simulator. Neither paired ELF contains these operations.

| Operation | Rattle MIR via LLVM |
|---|---:|
| 11. Rent transition | 107 (101–112) |
| 12. Compute budget and fee | 119 (116–126) |
| 13. Cost and priority | 137 (137–137) |
| 14. Block capacity | 102 (97–102) |

## Scope and artifacts

These local LiteSVM costs include dispatch, ABI checks and serialization. The experimental MIR-to-LLVM backend dispatches 14 operations and adds runtime safety checks. Both paired images dispatch 10. The differences cannot be attributed to language choice alone. The replay does not measure complete protocol transactions, validator throughput or mainnet execution. Passing the fixtures does not prove compiler correctness.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| Rattle ELF | 18,104 | `edd7674f7a6a92f77e28415ce7601cb577e14e04a895cc86a3570e14578a4fdc` |
| `comparison.tsv` | 45,339 | `3f5af1ae53ad8ec7930caca49b1475f453456f692cc0bd044f1bfac51cba119a` |
| `full.tsv` | 310,144 | `5fed95cd8de78c133cc691df2ace863b307c08f58de10d3b076583e39b547329` |
