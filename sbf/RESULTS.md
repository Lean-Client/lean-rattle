# Local sBPF v3 results

| Backend | ELF bytes | .text bytes | SHA-256 |
|---|---:|---:|---|
| Lean | 13,576 | 13,240 | `d34a38ba1fbc4985d3d6f8d683f9fd6192d0f69912e3ff84a524194af0a2c8ed` |
| Shared .rt via Rust | 14,392 | 13,864 | `8e021d0edb063389a1300c5a1388e8f7eae4cd52665fc9e18f0d2c5bc5130281` |

1,840 paired cases passed, repeated three times on each image. The 1,200 boundary cases include 648 successes and 552 rejections. Five additional malformed account or instruction layouts failed on each image as expected.

Only seeded successful samples contribute to the CU measurements below. Each operation has 64 samples. Ranges show observed minima and maxima.

| Operation | Lean median | Rust median | Lean range | Rust range |
|---|---:|---:|---:|---:|
| 1. Wallet allowance | 133 | 273 | 90–134 | 272–273 |
| 2. Receipt claim | 2,140 | 893.5 | 1,120–2,140 | 649–943 |
| 3. Input-fee swap | 2,528 | 1,122 | 1,544–3,516 | 1,079–1,169 |
| 4. Output-fee swap | 2,047 | 1,111 | 1,553–3,525 | 1,071–1,162 |
| 5. Add liquidity | 4,456 | 1,855 | 2,442–4,457 | 1,165–1,858 |
| 6. Remove liquidity | 2,117 | 944 | 2,117–2,117 | 941–945 |
| 7. Pump purchase | 4,267 | 1,896 | 1,398–4,272 | 1,829–1,898 |
| 8. Fee schedule | 229 | 365 | 166–16,940 | 284–8,851 |
| 9. Vesting | 88 | 151 | 88–89 | 151–152 |
| 10. Vault coverage | 71 | 131 | 71–71 | 131–131 |

The Rust column uses Solana's Rust compiler on the shared source. These are isolated instruction costs, including both adapters’ dispatch and serialization. See [the harness](README.md) for the scope and replay command.

* `build/cases.txt` SHA-256 `08768bd93ad1c878ddecb4acbbaecc57f0f4a41611a00da13824ed273dcae983`
* `build/results.tsv` SHA-256 `f9462dd378b2fe7fd1f02b8e6fb0378a9df6553ab2b3f90564af3aa0b430dc4e`
