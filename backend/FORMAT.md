# Reading Rattle MIR

The input is the **per-crate binary** produced by the `mir` step of [Rattle at 3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler). This format is internal to that compiler build. Its [writer](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/cli/src/steps.rt#L121-L131) emits a `(Unit, Foreign)` pair. Rattle's [interpreter](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/cli/rattle/src/interpret.rt#L17-L47) reads the pair with `disk::read_with_limits`. The separate `verdict --mir` step emits a whole-program file with a different layout.

[envelope.py](envelope.py) returns the functions in file order as `(integer ItemId, qualified name, packed function bytes)`. Its scope ends at the packed bytes. The inner decoder must validate their syntax, supported operations, types and call targets before emitting code.

## File layout

All fixed-width integers use little-endian order. A compact unsigned length below 255 occupies one byte. Larger lengths use `ff` followed by a fixed-width 32-bit integer. The outer reader rejects long forms of smaller numbers.

| Field | Encoding | Accepted here |
|---|---|---|
| Header | ASCII line ending in LF | `rattle 178810e5606b0129 mir` |
| Versions | u64 length, payload, checksum | 10 bytes after the length, including the checksum. Two empty lists encode `Versions::none()` |
| Configuration | u32 type depth, checksum | Default depth 128 |
| Functions | Compact count, then named records | At least one function |
| Declarations | Compact count | Zero |
| Foreign function names | Compact count | Zero |
| Final checksum | u64 | Covers the three preceding lists exactly, with no trailing data |

Each named record consists of a u64 item ID, a compact byte count, that many UTF-8 bytes of name, a **fixed-width u32** byte count, and that many packed function bytes. The reader accepts ordinary ASCII identifiers separated by `::`. It rejects malformed names, empty function blobs, mismatched IDs and duplicate names or IDs. Compiler-generated names outside this subset require a deliberate extension.

The three checksums follow [encoding/src/checksum.rt](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/encoding/src/checksum.rt). Each includes a final zero-padded block, even when the data length is already a multiple of 32. Checksums detect accidental corruption. Only feed this experimental backend output from a trusted compiler run.

## Function references

[ItemId](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/base/src/item.rt#L45-L91) uses 64-bit FNV-1a starting at `0xcbf29ce484222325`. Feed each UTF-8 path component followed by the single byte `ff`, including the last component. The `::` characters themselves are omitted. The `item_id` helper reproduces this calculation.

The [resolver](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/resolve/src/collect/impl_name.rt#L6-L36) names the unsigned integer implementation `impl-u64`. Its [arithmetic methods](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/library/core/src/num/unsigned/arithmetic.rt) have the prefix `core::num::unsigned::arithmetic::impl-u64::`. For example, the validator kernels' reference to `wrapping_add` resolves to decimal ID `18047817350360719895`. These IDs identify upstream methods. Backend support for a method also requires implementing and checking its semantics.

| u64 method | Derived ItemId |
|---|---|
| `wrapping_add` | `0xfa76ba423b61e217` |
| `wrapping_sub` | `0x9d483fb40cb3823c` |
| `wrapping_mul` | `0x5e86e360af7bd568` |
| `saturating_add` | `0x16196e383c83c859` |
| `saturating_sub` | `0x81f43ac672c274e6` |
| `saturating_mul` | `0xd97606d7be2ff9e2` |

## Offline test

From the study root run `python3 -B backend/test_envelope.py`. The tests include an exact 241-byte compiler output for a single `program::run` function, each possible truncation of that file, compact counts on either side of 255, malformed records and unsupported sections. No Rattle installation is needed for this test.
