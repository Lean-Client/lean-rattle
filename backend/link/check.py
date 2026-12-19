"""Structural checks for this static, two-segment sBPF v3 benchmark."""
from pathlib import Path
import struct
import sys


def check(ok, message):
    if not ok:
        raise SystemExit(f"Invalid benchmark ELF: {message}")


data = Path(sys.argv[1]).read_bytes()
check(data[:6] == b"\x7fELF\x02\x01", "expected little-endian ELF64")
kind, machine, _, entry, phoff, shoff, flags, _, phsize, phnum, shsize, shnum, names = (
    struct.unpack_from("<HHIQQQIHHHHHH", data, 16)
)
check((kind, machine, flags) == (3, 247, 3), "expected EM_BPF, ET_DYN, sBPF v3")
check(phsize == 56 and shsize == 64, "unexpected ELF record sizes")
headers = [struct.unpack_from("<IIQQQQ", data, shoff + i * shsize) for i in range(shnum)]
name_offset = headers[names][4]
for off, kind, flags, _, _, length in headers:
    name = data[name_offset + off:].split(b"\0", 1)[0]
    if length:
        check(kind not in (4, 6, 9, 11), f"dynamic or relocation section {name!r}")
        if flags & 2:
            check(name in (b".text", b".rodata"), f"unexpected allocated section {name!r}")

loads = []
for i in range(phnum):
    tag, perm, start, va, _, size, mem, _ = struct.unpack_from("<IIQQQQQQ", data, phoff + i * phsize)
    if tag == 1:
        check(start + size <= len(data) and mem == size, "invalid segment bounds")
        loads.append((perm, va, size))
check(len(loads) == 2 and loads[0][:2] == (4, 0) and loads[1][:2] == (1, 1 << 32),
      "expected read-only data at 0 and executable code at 2^32")
_, base, length = loads[1]
check(entry % 8 == length % 8 == 0 and base <= entry < base + length, "bad entrypoint or code length")
