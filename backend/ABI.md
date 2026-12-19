# Solana instruction ABI

`abi.emit(inputs, outputs, signer=False, stateful=False)` emits one LLVM IR definition, `i64 @entrypoint(ptr %base)`. Supply the module's target settings and kernel definition separately. The default call is `void @rt_main(ptr %out, ptr %in)`. Each width is a compile-time count of 1–64 little-endian u64 words. The input is a single instruction without the host benchmark's repeat and row counts.

The aligned Solana loader passes one nonduplicate, writable, nonexecutable result account. Its owner must equal the invoked program ID. Set `signer=True` to require the result account itself to sign. Otherwise the signer bit may be 0 or 1.

## Signed state updates

With `stateful=True` the builder requires `signer=True`. The same account supplies the previous state and receives the next state. The kernel signature becomes `void @rt_main(ptr %out, ptr %in, ptr %state)`. The instruction contains exactly `inputs` words. Both state arrays contain `outputs` words. After validating the envelope, the wrapper copies the old account data to a private snapshot. Treat that snapshot as read-only. The account receives the new words only when the kernel returns a nonzero first word. A failure leaves the previous state intact.

[Counter](examples/counter.rt) uses `abi.emit(2, 2, signer=True, stateful=True)`. Supply the expected old count and an increment. A fresh account is `[0, 0]`. A successful update stores `[1, new_count]`. The example rejects an unknown version, a nonzero count on a fresh account, a stale expected count or a sum above the u64 maximum. A zero increment is valid. The expected count checks freshness only when the count has changed.

Each [counter case](examples/counter.txt) is independent. The row contains a label, two instruction words, two previous state words and two expected output words. An expected pair of zeros means rejection with rollback, so the account retains its previous bytes.

## Byte offsets

For `abi.emit(10, 6)`, the account holds 48 bytes and the instruction holds 80 bytes. Let `D = 8 * outputs` and `I = 8 * inputs`.

| Field | Offset | 10 → 6 | Check |
|---|---:|---:|---|
| Account count | 0 | 0 | u64 equals 1 |
| Account marker | 8 | 8 | u8 equals 255 |
| Signer, writable, executable | 9–11 | 9–11 | canonical flags, writable only, signer policy above |
| Account owner | 48 | 48 | all four words match the program ID |
| Account data length | 88 | 88 | u64 equals D |
| Account data | 96 | 96 | D bytes, written only on success |
| Instruction length | 96 + D + 10,240 + 8 | 10,392 | u64 equals I |
| Instruction data | 96 + D + 10,240 + 16 | 10,400 | I bytes |
| Program ID | 96 + D + 10,240 + 16 + I | 10,480 | 32 bytes |

The loader reserves 10,240 bytes for account growth and eight for the rent epoch after the account data. Whole words require no extra alignment padding.

## Failure and trust boundaries

The entrypoint checks for a nonzero, eight-byte-aligned pointer and branches on each header field before accessing the next variable-length region. Volatile loads keep reads after their guards. A malformed envelope returns `Custom(1)` before calling the kernel. The kernel receives a zero-initialized private output buffer and a pointer to validated instruction bytes. A zero first output word returns `Custom(2)`. On any nonzero status, the entrypoint writes all output words to the account and returns success.

This ABI assumes the loader supplies the entire serialized region consistent with its lengths. The one-pointer signature has no total byte count. A forged pointer or physically truncated memory cannot be validated by this wrapper. The kernel must respect all buffer bounds, treat instruction and state inputs as read-only and avoid retaining pointers. At the maximum state width, output and snapshot together consume 1,024 bytes of stack before compiler optimizations. The caller must verify stack and compute budgets for the linked image.

The default policy lets any caller overwrite a matching program-owned account. Use isolated scratch accounts for these experiments. Owner, length and optional signer checks alone cannot identify protocol state or authorize asset movement. A stateful program must validate its own state format and transition rules. The wrapper has no expected account address and performs no token operation or cross-program call.

Run `python3 -B -m unittest backend.test_abi` from the repository root for structural checks. With LLVM 18 or later on PATH the suite also assembles three stateless and two stateful sample layouts. These checks leave runtime validation to the local VM harness.

## Developer example

[arithmetic.rt](examples/arithmetic.rt) accepts a 10-word instruction and returns six words. Operations 2, 3 and 4 compare identical additions. With inputs `2^64 − 1` and `1`, wrapping returns zero with a success flag, saturation returns the maximum, and ordinary addition exercises the backend's overflow rejection.

`python3 -B backend/examples/arithmetic.py` emits 60 labeled rows for the [local instruction runner](vm/README.md). Of these, 14 intentionally violate an arithmetic or bounds check. Use them only with a backend providing the runtime guards. Plain Rattle assigns proof obligations to ordinary arithmetic and indexing. An unchecked native build can omit these checks. This corpus covers opcodes 1–10.
