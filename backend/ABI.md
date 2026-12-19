# Solana instruction ABI

`abi.emit(inputs, outputs, signer=False, stateful=False, accounts=1)` emits one LLVM IR definition, `i64 @entrypoint(ptr %base)`. Supply the module's target settings and kernel definition separately. The default call is `void @rt_main(ptr %out, ptr %in)`. Each width is a compile-time count of 1–64 little-endian u64 words. The input is a single instruction without the host benchmark's repeat and row counts.

By default the aligned Solana loader passes one nonduplicate, writable, nonexecutable result account. Its owner must equal the invoked program ID. Set `signer=True` to require the result account itself to sign. Otherwise the signer bit may be 0 or 1.

## Signed state updates

With `stateful=True` the builder requires `signer=True`. In single-account mode the same account supplies the previous state and receives the next state. The kernel signature becomes `void @rt_main(ptr %out, ptr %in, ptr %state)`. The instruction contains exactly `inputs` words. Both state arrays contain `outputs` words. After validating the envelope, the wrapper copies the old account data to a private snapshot. Treat that snapshot as read-only. The account receives the new words only when the kernel returns a nonzero first word. A failure leaves the previous state intact.

[Counter](examples/counter.rt) uses `abi.emit(2, 2, signer=True, stateful=True)`. Supply the expected old count and an increment. A fresh account is `[0, 0]`. A successful update stores `[1, new_count]`. The example rejects an unknown version, a nonzero count on a fresh account, a stale expected count or a sum above the u64 maximum. A zero increment is valid. The expected count checks freshness only when the count has changed.

Each [counter case](examples/counter.txt) is independent. The row contains a label, two instruction words, two previous state words and two expected output words. An expected pair of zeros means rejection with rollback, so the account retains its previous bytes.

## Two signed accounts

Set `accounts=2` together with `signer=True` and `stateful=True`. The caller supplies two distinct, writable, nonexecutable accounts owned by the invoked program. Both must sign. The wrapper rejects duplicate markers and also compares the two full 32-byte account addresses. The total `outputs` width must be even, from 2 through 64. Each account holds exactly half that many words.

The kernel still receives `void @rt_main(ptr %out, ptr %in, ptr %state)`. The private snapshot concatenates both accounts in instruction order. Return the two replacements in that same order, each beginning with its own status word. The wrapper checks words 0 and `outputs / 2` before writing either account. Both must be nonzero. A zero in either position returns `Custom(2)` with both accounts unchanged.

[Arcade co-op](examples/arcade.rt) uses `abi.emit(3, 4, signer=True, stateful=True, accounts=2)`. The players sign to move fictional arcade points. The first [fixture](examples/arcade.txt) has an instruction of `[7, 5, 3]`, meaning the two expected scores are 7 and 5 and the gift is 3 points. The kernel receives a snapshot of `[1, 7, 1, 5]` and returns `[1, 4, 1, 8]`. Repeating this instruction against the new scores fails the expected-score check. Each fixture contains a label, three instruction words, four snapshot words and four expected result words. These examples move no tokens.

## Byte offsets

Let `D = 8 * outputs / accounts` be the data size of one account in bytes. Let `I = 8 * inputs` be the instruction size. One account record spans `S = 88 + D + 10,240 + 8` bytes. The loader reserves 10,240 bytes for account growth and eight for the rent epoch after each account's data. Whole words require no extra alignment padding.

The account count is a u64 at offset 0 and must equal `accounts`. In the table, `A = 8 + index * S` starts a record at zero-based account `index`. The instruction length is at `L = 8 + accounts * S`. The last two columns show byte offsets for the single-account benchmark and the paired arcade example.

| Field | Offset | Check | 10 → 6 | 3 → 4 paired |
|---|---|---|---:|---:|
| Account marker | A | u8 equals 255 | 8 | 8, 10360 |
| Signer, writable, executable | A + 1 through A + 3 | canonical flags and signer policy | 9–11 | 9–11, 10361–10363 |
| Account key | A + 8 | pair must be distinct | 16 | 16, 10368 |
| Account owner | A + 40 | all four words match program ID | 48 | 48, 10400 |
| Account data length | A + 80 | u64 equals D | 88 | 88, 10440 |
| Account data | A + 88 | D bytes, written only on success | 96 | 96, 10448 |
| Instruction length | L | u64 equals I | 10392 | 20712 |
| Instruction data | L + 8 | I bytes | 10400 | 20720 |
| Program ID | L + 8 + I | 32 bytes | 10480 | 20744 |

## Failure and trust boundaries

The entrypoint checks for a nonzero, eight-byte-aligned pointer and branches on each header field before accessing the next variable-length region. Volatile loads keep reads after their guards. A malformed envelope returns `Custom(1)` before calling the kernel. The kernel receives a zero-initialized private output buffer and a pointer to validated instruction bytes. A zero status for any account returns `Custom(2)`. When all statuses are nonzero the entrypoint writes all output words and returns success.

This ABI assumes the loader supplies the entire serialized region consistent with its lengths. The one-pointer signature has no total byte count. A forged pointer or physically truncated memory cannot be validated by this wrapper. The kernel must respect all buffer bounds, treat instruction and state inputs as read-only and avoid retaining pointers. At the maximum state width, output and snapshot together consume 1,024 bytes of stack before compiler optimizations. The caller must verify stack and compute budgets for the linked image.

The default policy lets any caller overwrite a matching program-owned account. Use isolated scratch accounts for these experiments. Owner, length and optional signer checks alone cannot identify protocol state or authorize asset movement. A stateful program must validate its own state format and transition rules. The wrapper has no expected account address and performs no token operation or cross-program call.

Run `python3 -B -m unittest backend.test_abi` from the repository root for structural checks. With LLVM 18 or later on PATH the suite also assembles three stateless, two single-account stateful and three paired layouts. These checks leave runtime validation to the local VM harness.

## Developer example

[arithmetic.rt](examples/arithmetic.rt) accepts a 10-word instruction and returns six words. Operations 2, 3 and 4 compare identical additions. With inputs `2^64 − 1` and `1`, wrapping returns zero with a success flag, saturation returns the maximum, and ordinary addition exercises the backend's overflow rejection.

`python3 -B backend/examples/arithmetic.py` emits 60 labeled rows for the [local instruction runner](vm/README.md). Of these, 14 intentionally violate an arithmetic or bounds check. Use them only with a backend providing the runtime guards. Plain Rattle assigns proof obligations to ordinary arithmetic and indexing. An unchecked native build can omit these checks. This corpus covers opcodes 1–10.
