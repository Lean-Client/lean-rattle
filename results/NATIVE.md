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
| 1. Wallet allowance | Lean | 58.42 [54.77, 61.65] | 32.01 | 58.55 | 7,208 |
| 1. Wallet allowance | Lean + C | 58.96 [58.35, 59.96] | 49.86 | 59.12 | 6,960 |
| 1. Wallet allowance | Rattle | 4.23 [4.05, 4.33] | 3.53 | 4.32 | 604 |
| 2. Receipt claim | Lean | 498.58 [480.79, 516.73] | 491.64 | 498.84 | 5,376 |
| 2. Receipt claim | Lean + C | 71.80 [69.31, 111.09] | 57.27 | 71.96 | 5,376 |
| 2. Receipt claim | Rattle | 9.04 [8.89, 9.19] | 8.47 | 9.16 | 604 |
| 3. Input-fee swap | Lean | 876.07 [860.15, 908.14] | 860.11 | 876.33 | 5,376 |
| 3. Input-fee swap | Lean + C | 147.86 [133.45, 158.07] | 124.55 | 148.05 | 5,376 |
| 3. Input-fee swap | Rattle | 12.30 [11.86, 12.45] | 11.69 | 12.42 | 604 |
| 4. Output-fee swap | Lean | 873.04 [848.38, 885.86] | 813.66 | 873.47 | 5,376 |
| 4. Output-fee swap | Lean + C | 143.00 [132.62, 152.98] | 123.02 | 143.16 | 5,376 |
| 4. Output-fee swap | Rattle | 12.55 [12.15, 12.57] | 11.79 | 12.64 | 604 |
| 5. Add liquidity | Lean | 1471.62 [1419.14, 1510.83] | 1425.90 | 1472.12 | 5,376 |
| 5. Add liquidity | Lean + C | 125.23 [124.66, 136.73] | 118.60 | 125.34 | 5,376 |
| 5. Add liquidity | Rattle | 14.23 [14.01, 14.65] | 13.65 | 14.37 | 604 |
| 6. Remove liquidity | Lean | 622.49 [613.48, 645.48] | 615.66 | 622.73 | 5,376 |
| 6. Remove liquidity | Lean + C | 73.99 [70.12, 96.13] | 49.01 | 75.69 | 5,376 |
| 6. Remove liquidity | Rattle | 9.06 [8.65, 9.20] | 8.45 | 9.19 | 604 |
| 7. Pump purchase | Lean | 793.47 [771.84, 804.46] | 771.27 | 793.77 | 5,376 |
| 7. Pump purchase | Lean + C | 231.95 [225.11, 270.88] | 216.13 | 232.17 | 5,376 |
| 7. Pump purchase | Rattle | 39.06 [38.52, 40.16] | 38.38 | 39.23 | 604 |
| 8. Fee schedule | Lean | 1277.89 [1263.76, 1294.16] | 1269.98 | 1278.16 | 5,376 |
| 8. Fee schedule | Lean + C | 222.54 [208.24, 231.34] | 202.40 | 222.66 | 5,120 |
| 8. Fee schedule | Rattle | 24.34 [24.11, 25.44] | 23.74 | 24.49 | 604 |
| 9. Vesting | Lean | 44.40 [43.17, 50.90] | 34.43 | 44.56 | 5,376 |
| 9. Vesting | Lean + C | 50.62 [43.14, 80.76] | 36.63 | 50.85 | 5,376 |
| 9. Vesting | Rattle | 5.45 [5.44, 5.55] | 4.88 | 5.55 | 604 |
| 10. Vault coverage | Lean | 72.84 [70.76, 96.36] | 66.48 | 72.97 | 5,376 |
| 10. Vault coverage | Lean + C | 72.01 [70.37, 77.94] | 63.36 | 72.17 | 5,376 |
| 10. Vault coverage | Rattle | 4.66 [4.46, 4.78] | 4.03 | 4.78 | 604 |
| 11. Rent transition | Lean | 41.46 [39.18, 55.03] | 34.07 | 41.64 | 5,376 |
| 11. Rent transition | Lean + C | 40.48 [39.92, 45.82] | 16.66 | 40.62 | 5,376 |
| 11. Rent transition | Rattle | 5.28 [5.25, 5.57] | 4.69 | 5.36 | 604 |
| 12. Budget and fee | Lean | 73.62 [51.37, 97.17] | 67.30 | 73.80 | 5,376 |
| 12. Budget and fee | Lean + C | 49.37 [46.55, 52.33] | 40.86 | 49.61 | 5,376 |
| 12. Budget and fee | Rattle | 5.51 [5.46, 5.68] | 4.95 | 5.59 | 604 |
| 13. Leader ranking | Lean | 48.03 [44.55, 89.59] | 37.77 | 48.19 | 5,376 |
| 13. Leader ranking | Lean + C | 44.14 [42.51, 48.67] | 9.25 | 44.29 | 5,376 |
| 13. Leader ranking | Rattle | 7.26 [6.93, 7.38] | 6.64 | 7.35 | 604 |
| 14. Block capacity | Lean | 40.19 [39.22, 61.25] | 34.42 | 40.33 | 5,376 |
| 14. Block capacity | Lean + C | 42.08 [40.64, 56.39] | 32.45 | 42.25 | 5,376 |
| 14. Block capacity | Rattle | 4.30 [4.28, 4.35] | 3.73 | 4.40 | 604 |
