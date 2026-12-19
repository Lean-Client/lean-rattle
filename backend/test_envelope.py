"""Offline tests of the per-crate MIR envelope. No compiler is invoked."""
import struct
import unittest

if __package__:
    from . import envelope
else:
    import envelope


# Captured output from the pinned compiler's one-function probe. Keep the
# original three checksums so a change to the parser cannot redefine them.
PREFIX = b"rattle 178810e5606b0129 mir\n" + bytes.fromhex("""
    0a 00 00 00 00 00 00 00 00 00 54 b1 24 6f fb bd 6d 1a
    80 00 00 00 de f4 05 de c1 87 2b c5
""")
PROBE = bytes.fromhex("""
    00 04 0f 00 00 00 00 06 03 05 01 00 00 00 00 00 00 00 06 00
    01 02 02 00 00 00 09 02 09 02 0e 11 00 00 00 05 09 02 06 03
    02 06 03 05 05 02 06 02 00 04 05 05 00 02 59 00 00 00 06 01
    09 02 08 50 00 00 00 01 00 01 09 02 00 00 00 00 04 00 01 02
    00 00 00 00 00 00 00 00 00 0c 0e 00 01 09 02 02 03 00 00 00
    01 00 04 00 05 0d 00 0c 06 03 00 00 03 02 00 00 06 03 00 05
    01 06 03 01 00 00 00 00 00 00 00 00 02 0a 09 02 00 02 02 00
    00 00 00 03 0d 00 02
""")
GOLDEN = (PREFIX + bytes.fromhex("01 52 5e e6 6a aa 0d 5b 97 0c") + b"program::run"
          + struct.pack("<I", 147) + PROBE + bytes.fromhex("00 00 1c 2a 9f e9 23 e8 2f 3f"))


def checked(data):
    return data + struct.pack("<Q", envelope._checksum(memoryview(data)))


def compact(n):
    return bytes([n]) if n < 255 else struct.pack("<BI", 255, n)


def record(item=None, name=b"example::run", body=PROBE):
    if item is None:
        item = envelope.item_id(name.decode())
    return (struct.pack("<Q", item) + compact(len(name)) + name
            + struct.pack("<I", len(body)) + body)


class TestEnvelope(unittest.TestCase):
    def test_captured_file(self):
        self.assertEqual(envelope.unpack(GOLDEN), [(0x975B0DAA6AE65E52, "program::run", PROBE)])

    def test_item_ids(self):
        self.assertEqual(envelope.item_id("program::run"), 0x975B0DAA6AE65E52)
        self.assertEqual(envelope.item_id("core::num::unsigned::arithmetic::impl-u64::wrapping_add"),
                         18047817350360719895)

    def test_compact_boundaries(self):
        for count in (254, 255, 256):
            names = [f"test::f{i}".ljust(count, "_").encode() for i in range(count)]
            payload = compact(count) + b"".join(record(name=name) for name in names)
            records = envelope.unpack(PREFIX + checked(payload + b"\0\0"))
            self.assertEqual([row[1] for row in records], [name.decode() for name in names])

    def test_every_truncation(self):
        for n in range(len(GOLDEN)):
            with self.assertRaises(ValueError):
                envelope.unpack(GOLDEN[:n])

    def test_header_and_checksums(self):
        for offset in (0, 7, 24, 28, 36, 45, 46, 57, 72, 125, -1):
            data = bytearray(GOLDEN)
            data[offset] ^= 1
            with self.assertRaises(ValueError):
                envelope.unpack(bytes(data))

    def test_unsupported_configuration(self):
        with self.assertRaisesRegex(ValueError, "type depth"):
            envelope.unpack(PREFIX[:-12] + checked(struct.pack("<I", 64)) + GOLDEN[len(PREFIX):])
        with self.assertRaisesRegex(ValueError, "link versions"):
            envelope.unpack(PREFIX[:36] + checked(b"\1\0") + GOLDEN[46:])

    def test_reject_even_with_valid_checksum(self):
        f = record()
        for payload in (
            b"\x00\0\0",                          # no functions
            b"\xff\x01\0\0\0" + f + b"\0\0",    # long form of 1
            compact(2**32 - 1) + f + b"\0\0",
            b"\1" + record(item=1, name=b"bad::\xff") + b"\0\0",
            b"\1" + record(name=b"bad::f\n") + b"\0\0",
            b"\1" + record(body=b"") + b"\0\0",
            b"\1" + f[:-5] + b"\0\0",
            b"\2" + f + record(item=2) + b"\0\0",
            b"\2" + f + f + b"\0\0",
            b"\1" + f + b"\1\0",
            b"\1" + f + b"\0\1",
            b"\1" + f + b"\0\0\0",
        ):
            with self.assertRaises(ValueError):
                envelope.unpack(PREFIX + checked(payload))


if __name__ == "__main__":
    unittest.main()
