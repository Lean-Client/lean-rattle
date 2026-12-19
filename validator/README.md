# Replay against the upstream validator

The study ports four runtime decisions from [Lean Solana Client at ab94d3d](https://github.com/Lean-Client/lean-Solana-client/tree/ab94d3d292f113bc00faf8f703fc95fe049c5c72). Comparing two ports with a Python model can miss a misunderstanding shared by all three. This check imports the upstream implementations and asks them for the same answers.

## Offline replay

Use an existing local Git repository containing that revision and an installed Lean 4.36.0 toolchain available through Elan. From the study root, run

```sh
python3 -B vectors/generate.py
LEAN_NUM_THREADS=2 nice -n 19 python3 -B validator/check.py /path/to/lean-Solana-client
```

The script reads the pinned Git blobs for the 37 modules imported by `Solana.Leader`, including the module itself. It compiles them with the official Lean toolchain in a fresh temporary directory and runs [Probe.lean](Probe.lean) with the Lean interpreter. The validator checkout, its build cache and its current branch are untouched. No node, ledger, RPC, signing keys or downloads are required.

The probe evaluates the [same vectors](../vectors/) used in the native parity test. It compares all six output words directly against each corresponding `.out` row. Run native parity separately to check both compiled ports against those same answers.

| Runtime decision | Timed inputs replayed | Extra edge inputs | Mismatches |
|---|---:|---:|---:|
| 11 · Rent transition | 1,024 | 168 | 0 |
| 12 · Compute budget and fee | 1,024 | 170 | 0 |
| 13 · Cost and priority | 1,024 | 49 | 0 |
| 14 · Block capacity | 1,024 | 136 | 0 |
| **Total** | **4,096** | **523** | **0** |

## What the probe calls

- **Rent.** It builds a Rent sysvar containing the row's rate and the binary representation of 1.0 or 2.0. [Bank.minimumBalance and Bank.rentAllowed](https://github.com/Lean-Client/lean-Solana-client/blob/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana/Bank.lean#L260-L269) use [Machine.rentMinimum](https://github.com/Lean-Client/lean-Solana-client/blob/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana/SbpfBase.lean#L1082-L1089). Other floating-point thresholds are outside the study.
- **Budget.** The probe constructs four legacy budget instructions or a v1 configuration with every setting present. [Bank.budget](https://github.com/Lean-Client/lean-Solana-client/blob/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana/Bank.lean#L466-L544) rejects 45 selected boundary cases. On accepted budgets, the probe calls [Bank.process](https://github.com/Lean-Client/lean-Solana-client/blob/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana/Bank.lean#L635-L652) with signature verification disabled and an empty in-memory bank. The bank computes the fee at 5,000 lamports per signature before looking up the payer. The probe requires the resulting receipt to say `AccountNotFound` and `charged = false`, then reads its fee. No balance is debited.
- **Cost and priority.** The probe constructs a v1 message with the requested static writable count, instruction data length and precompile count bytes. [Leader.cost and Leader.priority](https://github.com/Lean-Client/lean-Solana-client/blob/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana/Leader.lean#L86-L111) inspect those fields. The instruction bodies are synthetic and no precompiles execute.
- **Capacity.** The write set touches a new account, a cold account and the hottest account in the row. An unrelated full account stays outside the write set. [Costs.fits](https://github.com/Lean-Client/lean-Solana-client/blob/ab94d3d292f113bc00faf8f703fc95fe049c5c72/lib/Solana/Leader.lean#L230-L251) supplies the admission decision. The probe calls `Costs.add` on an immutable copy even on refusal to obtain the study's hypothetical totals.

## Scope

[check.py](check.py) selects by input fields alone. It replays every timed validator row and 523 of the 1,152 additional validator rows. The other 629 include values beyond the study's checked input domain and cases the fixture cannot represent, such as signature totals above 12 in a message with no extra signature counts, or more than 255 signatures in a single precompile count byte. The priority fixture reserves three program keys and allows up to 4,096 data bytes. The other edge rows remain part of native parity.

These results cover the four decisions on constructed in-memory values. They establish neither wire-level transaction validity nor validator throughput. The probe does not parse signed transactions, replay blocks, compare consensus behavior with Agave, or exercise the client's own compiler.
