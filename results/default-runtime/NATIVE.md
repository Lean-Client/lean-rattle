# Native CPU measurements

![Per-operation CPU medians](native.svg)

INTEL(R) XEON(R) GOLD 5515+ · CPU 31 · Linux 6.8.0-151-generic · Python 3.12.3

[Raw samples](native.csv) · [Hashes and fixture counts](run.json)

Each median uses 9 rounds of 512 passes over 1,024 rows. CPU time includes user and kernel time for one fresh child process per batch. Divide by decisions per batch for the ns figures. The brackets show the inclusive 25th and 75th percentiles. The delta column subtracts the four-pass CPU sample from the long sample in the same round and divides by the additional decisions before taking the median. This is a sensitivity check for startup and decoding. It retains dispatch and checksum work. Wall time includes scheduling and the parent’s fork and wait. RSS is the median child peak for long runs.

## Executable size

| Build | ELF bytes |
|---|---:|
| Lean | 5,503,048 |
| Lean + C | 5,502,648 |
| Rattle | 71,856 |

## Per-decision times and process memory

| Workload | Build | CPU ns [Q1, Q3] | Delta ns | Wall ns | Peak KiB |
|---|---|---:|---:|---:|---:|
| 1. Wallet allowance | Lean | 60.95 [57.28, 77.51] | 47.67 | 61.08 | 5,376 |
| 1. Wallet allowance | Lean + C | 59.08 [57.56, 68.25] | 48.88 | 59.25 | 5,376 |
| 1. Wallet allowance | Rattle | 4.40 [4.23, 4.75] | 3.69 | 4.50 | 604 |
| 2. Receipt claim | Lean | 493.01 [486.51, 518.64] | 453.36 | 493.25 | 5,376 |
| 2. Receipt claim | Lean + C | 73.58 [72.11, 108.72] | 62.23 | 73.69 | 5,376 |
| 2. Receipt claim | Rattle | 8.96 [8.77, 9.07] | 8.25 | 9.11 | 604 |
| 3. Input-fee swap | Lean | 855.78 [851.74, 867.37] | 846.49 | 856.08 | 5,376 |
| 3. Input-fee swap | Lean + C | 142.07 [134.89, 144.15] | 124.75 | 142.18 | 5,376 |
| 3. Input-fee swap | Rattle | 12.25 [11.38, 12.45] | 11.56 | 12.39 | 604 |
| 4. Output-fee swap | Lean | 887.84 [836.19, 925.35] | 879.86 | 888.10 | 5,376 |
| 4. Output-fee swap | Lean + C | 149.02 [138.07, 215.47] | 134.93 | 149.17 | 5,376 |
| 4. Output-fee swap | Rattle | 12.78 [12.38, 13.07] | 12.11 | 12.86 | 604 |
| 5. Add liquidity | Lean | 1423.81 [1401.25, 1452.07] | 1377.81 | 1424.10 | 5,376 |
| 5. Add liquidity | Lean + C | 144.08 [129.86, 147.61] | 122.62 | 144.26 | 5,376 |
| 5. Add liquidity | Rattle | 14.34 [14.19, 14.75] | 13.73 | 14.48 | 604 |
| 6. Remove liquidity | Lean | 620.52 [606.12, 645.15] | 613.89 | 620.79 | 5,376 |
| 6. Remove liquidity | Lean + C | 66.72 [66.55, 89.09] | 61.21 | 66.91 | 6,956 |
| 6. Remove liquidity | Rattle | 8.93 [8.75, 9.23] | 8.38 | 9.01 | 604 |
| 7. Pump purchase | Lean | 765.87 [744.25, 786.33] | 734.42 | 766.26 | 5,376 |
| 7. Pump purchase | Lean + C | 232.14 [219.59, 256.30] | 216.37 | 232.34 | 5,376 |
| 7. Pump purchase | Rattle | 39.67 [37.71, 40.21] | 39.05 | 39.78 | 604 |
| 8. Fee schedule | Lean | 1256.66 [1223.26, 1299.54] | 1216.30 | 1257.07 | 5,376 |
| 8. Fee schedule | Lean + C | 206.03 [199.39, 215.24] | 191.49 | 206.20 | 5,376 |
| 8. Fee schedule | Rattle | 24.10 [24.02, 24.47] | 23.51 | 24.24 | 604 |
| 9. Vesting | Lean | 47.92 [41.01, 94.71] | 37.99 | 48.09 | 5,376 |
| 9. Vesting | Lean + C | 44.73 [40.17, 89.68] | 35.61 | 44.88 | 6,952 |
| 9. Vesting | Rattle | 5.31 [5.06, 5.53] | 4.58 | 5.43 | 604 |
| 10. Vault coverage | Lean | 71.46 [68.18, 90.45] | 47.50 | 71.61 | 5,376 |
| 10. Vault coverage | Lean + C | 100.40 [70.51, 155.63] | 89.20 | 100.58 | 7,212 |
| 10. Vault coverage | Rattle | 4.69 [4.48, 4.79] | 4.12 | 4.81 | 604 |
| 11. Rent transition | Lean | 44.00 [39.04, 56.21] | 33.86 | 44.16 | 5,376 |
| 11. Rent transition | Lean + C | 40.60 [38.46, 42.70] | 32.88 | 40.74 | 5,376 |
| 11. Rent transition | Rattle | 5.46 [5.32, 5.54] | 4.80 | 5.56 | 604 |
| 12. Budget and fee | Lean | 49.83 [48.33, 55.48] | 7.76 | 49.97 | 5,376 |
| 12. Budget and fee | Lean + C | 59.28 [46.68, 87.99] | 44.40 | 59.45 | 5,376 |
| 12. Budget and fee | Rattle | 5.39 [5.30, 5.75] | 4.79 | 5.48 | 604 |
| 13. Leader ranking | Lean | 42.67 [42.60, 97.50] | 36.18 | 42.83 | 5,376 |
| 13. Leader ranking | Lean + C | 50.00 [46.77, 97.55] | 35.62 | 50.22 | 5,376 |
| 13. Leader ranking | Rattle | 7.20 [6.99, 7.43] | 6.64 | 7.29 | 604 |
| 14. Block capacity | Lean | 40.98 [39.42, 53.68] | 29.74 | 41.12 | 5,376 |
| 14. Block capacity | Lean + C | 48.18 [41.18, 71.62] | 31.02 | 48.49 | 5,376 |
| 14. Block capacity | Rattle | 4.20 [4.12, 4.44] | 3.61 | 4.30 | 604 |
