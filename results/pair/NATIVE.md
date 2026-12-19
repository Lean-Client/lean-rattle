# Native CPU measurements

![Per-operation CPU medians](native.svg)

INTEL(R) XEON(R) GOLD 5515+ · CPU 31 · Linux 6.8.0-151-generic · Python 3.12.3

[Raw samples](native.csv) · [Hashes and fixture counts](run.json)

Each median uses 9 rounds of 512 passes over 1,024 rows. CPU time includes user and kernel time for one fresh child process per batch. Divide by decisions per batch for the ns figures. The brackets show the inclusive 25th and 75th percentiles. The delta column subtracts the four-pass CPU sample from the long sample in the same round and divides by the additional decisions before taking the median. This is a sensitivity check for startup and decoding. It retains dispatch and checksum work. Wall time includes scheduling and the parent’s fork and wait. RSS is the median child peak for long runs.

## Executable size

| Build | ELF bytes |
|---|---:|
| Lean | 5,503,048 |
| Rattle | 71,856 |

## Per-decision times and process memory

| Workload | Build | CPU ns [Q1, Q3] | Delta ns | Wall ns | Peak KiB |
|---|---|---:|---:|---:|---:|
| 1. Wallet allowance | Lean | 56.44 [56.10, 70.05] | 51.02 | 56.55 | 7,208 |
| 1. Wallet allowance | Rattle | 4.19 [4.11, 4.22] | 3.69 | 4.27 | 604 |
| 2. Receipt claim | Lean | 480.28 [475.99, 488.50] | 474.04 | 480.41 | 7,208 |
| 2. Receipt claim | Rattle | 9.04 [8.96, 9.16] | 8.55 | 9.16 | 604 |
| 3. Input-fee swap | Lean | 848.31 [825.41, 894.06] | 840.02 | 848.62 | 7,208 |
| 3. Input-fee swap | Rattle | 12.28 [11.69, 12.62] | 11.64 | 12.40 | 604 |
| 4. Output-fee swap | Lean | 868.38 [855.09, 876.12] | 862.74 | 868.58 | 7,204 |
| 4. Output-fee swap | Rattle | 12.57 [12.53, 12.65] | 11.96 | 12.70 | 604 |
| 5. Add liquidity | Lean | 1412.30 [1398.58, 1435.41] | 1389.66 | 1412.55 | 6,956 |
| 5. Add liquidity | Rattle | 14.29 [13.98, 14.61] | 13.70 | 14.45 | 604 |
| 6. Remove liquidity | Lean | 615.34 [605.89, 624.24] | 584.55 | 615.51 | 7,208 |
| 6. Remove liquidity | Rattle | 8.85 [8.72, 9.15] | 8.25 | 8.96 | 604 |
| 7. Pump purchase | Lean | 769.22 [762.26, 769.91] | 755.96 | 769.43 | 7,204 |
| 7. Pump purchase | Rattle | 39.11 [38.87, 39.70] | 38.60 | 39.28 | 604 |
| 8. Fee schedule | Lean | 1284.40 [1245.17, 1306.55] | 1249.49 | 1284.81 | 7,204 |
| 8. Fee schedule | Rattle | 24.84 [24.73, 24.91] | 24.19 | 24.93 | 604 |
| 9. Vesting | Lean | 42.32 [41.45, 56.06] | 36.14 | 42.42 | 7,208 |
| 9. Vesting | Rattle | 5.38 [5.37, 5.57] | 4.90 | 5.46 | 604 |
| 10. Vault coverage | Lean | 72.68 [69.84, 79.65] | 64.44 | 72.79 | 7,204 |
| 10. Vault coverage | Rattle | 4.59 [4.37, 4.92] | 4.05 | 4.67 | 604 |
| 11. Rent transition | Lean | 40.29 [37.98, 51.18] | 30.39 | 40.91 | 7,204 |
| 11. Rent transition | Rattle | 5.33 [5.25, 5.37] | 4.69 | 5.42 | 604 |
| 12. Budget and fee | Lean | 47.28 [46.22, 53.38] | 38.55 | 47.38 | 7,208 |
| 12. Budget and fee | Rattle | 5.47 [5.26, 5.73] | 4.84 | 5.54 | 604 |
| 13. Leader ranking | Lean | 44.27 [42.43, 47.84] | 36.43 | 44.43 | 7,204 |
| 13. Leader ranking | Rattle | 7.14 [6.93, 7.22] | 6.63 | 7.22 | 604 |
| 14. Block capacity | Lean | 38.97 [37.75, 91.06] | 33.55 | 39.06 | 7,204 |
| 14. Block capacity | Rattle | 4.32 [4.16, 4.43] | 3.80 | 4.40 | 604 |
