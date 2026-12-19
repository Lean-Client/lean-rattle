"""Read the per-crate binary emitted by the pinned Rattle `mir` command."""
import re
import struct

HEADER = b"rattle 178810e5606b0129 mir\n"
TYPE_DEPTH = 128
_NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*(?:::[A-Za-z_][A-Za-z_0-9]*)+")
_WORD = 0xD6B14C937E25A8F7
_STATE = 0x8F3AD52C69E41B7D
_MASK = (1 << 64) - 1


def item_id(path: str) -> int:
    """Rattle base/src/item.rt applies FNV-1a to each path segment and 0xff."""
    result = 0xCBF29CE484222325
    for segment in path.split("::"):
        for byte in segment.encode("utf-8") + b"\xff":
            result = (result ^ byte) * 0x100000001B3 & _MASK
    return result


def _mix(state: int, word: int) -> int:
    x = state ^ (word * _WORD & _MASK)
    return ((x << 29) | (x >> 35)) * _STATE & _MASK


def _checksum(data: memoryview) -> int:
    """Rattle encoding/src/checksum.rt, including the mandatory final block."""
    end = len(data) - len(data) % 32
    a = b = c = d = _STATE
    for w, x, y, z in struct.iter_unpack("<4Q", data[:end]):
        a, b, c, d = _mix(a, w), _mix(b, x), _mix(c, y), _mix(d, z)
    tail = bytes(data[end:]).ljust(32, b"\0")
    value = len(data)
    for acc, word in zip((a, b, c, d), struct.unpack("<4Q", tail)):
        value = _mix(value, _mix(acc, word))
    return value


class _Reader:
    def __init__(self, data: memoryview):
        self.data = data
        self.pos = 0

    def left(self) -> int:
        return len(self.data) - self.pos

    def take(self, n: int) -> memoryview:
        if n < 0 or n > self.left():
            raise ValueError("Truncated MIR or invalid length")
        start = self.pos
        self.pos += n
        return self.data[start:self.pos]

    def number(self, size: int) -> int:
        return int.from_bytes(self.take(size), "little")

    def compact(self) -> int:
        n = self.number(1)
        if n == 255:
            n = self.number(4)
            if n < 255:
                raise ValueError("Noncanonical MIR length")
        return n

    def checked(self, n: int, kind: str) -> memoryview:
        payload = self.take(n)
        if self.number(8) != _checksum(payload):
            raise ValueError(f"MIR {kind} checksum mismatch")
        return payload


def unpack(data: bytes) -> list[tuple[int, str, bytes]]:
    """Return (ItemId, qualified name, opaque PackedFunction) in file order.

    Accept only the standalone, function-only subset in FORMAT.md. Checking
    the contents of each PackedFunction is the inner decoder's responsibility.
    """
    file = _Reader(memoryview(data))
    if file.take(len(HEADER)) != HEADER:
        raise ValueError("Unsupported MIR header or compiler version")
    # Versions::none() consists of two empty lists plus the checksum.
    if file.number(8) != 10 or file.checked(2, "versions") != b"\0\0":
        raise ValueError("Unsupported MIR link versions")
    if int.from_bytes(file.checked(4, "configuration"), "little") != TYPE_DEPTH:
        raise ValueError("Unsupported MIR type depth")
    payload = _Reader(file.checked(file.left() - 8, "payload"))

    count = payload.compact()
    # Each record needs at least the ID, name length and packed length.
    if count == 0 or 13 * count + 2 > payload.left():
        raise ValueError("Invalid MIR function count")
    ids = set()
    names = set()
    functions = []
    for _ in range(count):
        ident = payload.number(8)
        name = bytes(payload.take(payload.compact())).decode("utf-8")
        if not _NAME.fullmatch(name):
            raise ValueError("Unsupported MIR function name")
        if ident != item_id(name):
            raise ValueError("MIR function ID does not match name")
        if ident in ids or name in names:
            raise ValueError("Duplicate MIR function ID or name")
        ids.add(ident)
        names.add(name)
        packed = bytes(payload.take(payload.number(4)))
        if not packed:
            raise ValueError("Empty packed MIR function")
        functions.append((ident, name, packed))

    if payload.compact():
        raise ValueError("Unsupported MIR declarations")
    if payload.compact():
        raise ValueError("Unsupported MIR foreign functions")
    if payload.left():
        raise ValueError("Trailing bytes in MIR payload")
    return functions
