"""Structural and LLVM syntax checks. No target code is executed."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

if __package__:
    from . import abi
else:
    import abi


class AbiTests(unittest.TestCase):
    def test_input_contract(self):
        for bad in (0, -1, 65, 1 << 128, 1.0, True, False, "6", None):
            with self.assertRaises(ValueError):
                abi.emit(bad, 1)
            with self.assertRaises(ValueError):
                abi.emit(1, bad)
        with self.assertRaises(TypeError):
            abi.emit(10, 6, signer=1)
        with self.assertRaises(TypeError):
            abi.emit(2, 2, signer=True, stateful=1)
        with self.assertRaisesRegex(ValueError, "signer=True"):
            abi.emit(2, 2, stateful=True)

    def test_two_account_contract(self):
        for bad in (0, -1, 3, False, True, 1.0, "2", None):
            with self.assertRaises(ValueError):
                abi.emit(2, 4, signer=True, stateful=True, accounts=bad)
        for signer, stateful in ((False, False), (True, False), (False, True)):
            with self.assertRaises(ValueError):
                abi.emit(2, 4, signer, stateful, accounts=2)
        for odd in range(1, 65, 2):
            with self.assertRaisesRegex(ValueError, "even"):
                abi.emit(2, odd, signer=True, stateful=True, accounts=2)

    def test_two_account_guards(self):
        # The quota example has two 16-byte states and 24 bytes of instruction data.
        ir = abi.emit(3, 4, signer=True, stateful=True, accounts=2)
        guards = [
            ("count", 0, 64, 2),
            ("unique", 8, 8, 255),
            ("signed", 9, 8, 1),
            ("writable", 10, 8, 1),
            ("executable", 11, 8, 0),
            ("data.len", 88, 64, 16),
            ("second.unique", 10360, 8, 255),
            ("second.signed", 10361, 8, 1),
            ("second.writable", 10362, 8, 1),
            ("second.executable", 10363, 8, 0),
            ("second.data.len", 10440, 64, 16),
            ("ix.len", 20712, 64, 24),
        ]
        self.assert_ordered_guards(ir, guards)
        self.assertIn("%in = getelementptr i8, ptr %base, i64 20720", ir)
        last = ir.index("ix.len.next:")
        for i in range(4):
            for name, offset in (("program", 20744), ("owner", 48), ("second.owner", 10400)):
                last = ir.index(f"%{name}{i}.addr = getelementptr i8, ptr %base, i64 {offset+8*i}", last)
                if name != "program":
                    last = ir.index(f"%{name}{i}.ok = icmp eq i64 %{name}{i}, %program{i}", last)
                    last = ir.index(f"br i1 %{name}{i}.ok, label %{name}{i}.next, label %invalid", last)
        # A duplicate marker is invalid, and even two full records must have
        # different addresses. Any of the 32 key bytes may distinguish them.
        for i in range(4):
            for name, offset in (("key", 16), ("second.key", 10368)):
                last = ir.index(f"%{name}{i}.addr = getelementptr i8, ptr %base, i64 {offset+8*i}", last)
            last = ir.index(f"%xor{i} = xor i64 %key{i}, %second.key{i}", last)
            prior = f"%diff{i-1}" if i else "0"
            last = ir.index(f"%diff{i} = or i64 {prior}, %xor{i}", last)
        last = ir.index("%distinct = icmp ne i64 %diff3, 0", last)
        last = ir.index("br i1 %distinct, label %distinct.next, label %invalid", last)
        self.assertGreater(ir.index("%old0.addr ="), last)

    def test_two_account_commit(self):
        for n in range(1, 33):
            ir = abi.emit(5, 2*n, signer=True, stateful=True, accounts=2)
            before, commit = ir.split("\ncommit:\n")
            snapshot, gates = before.split("call void @rt_main(ptr %out, ptr %in, ptr %state)")
            self.assertNotIn("%dest", before)
            self.assertNotIn("store ", gates)
            self.assertIn("%first.ok = icmp ne i64 %result0, 0", gates)
            self.assertIn(f"%second.ok = icmp ne i64 %result{n}, 0", gates)
            self.assertIn("%accepted = and i1 %first.ok, %second.ok", gates)
            self.assertIn("br i1 %accepted, label %commit, label %rejected", gates)
            for i in (0, n):
                self.assertIn(f"%result{i} = load i64, ptr %word{i}, align 8", gates)
            self.assertEqual(commit.count("store volatile i64"), 2*n)
            for i in range(2*n):
                # Each second-half word is separated from a contiguous word
                # array by padding, rent epoch and the next account header.
                offset = 96 + 8*i + (10240 + 8 + 88 if i >= n else 0)
                self.assertIn(f"%old{i}.addr = getelementptr i8, ptr %base, i64 {offset}", snapshot)
                self.assertIn(f"%snapshot{i} = getelementptr i64, ptr %state, i64 {i}", snapshot)
                self.assertIn(f"store volatile i64 %old{i}, ptr %snapshot{i}", snapshot)
                self.assertIn(f"%dest{i} = getelementptr i8, ptr %base, i64 {offset}", commit)
                self.assertIn(f"store volatile i64 %result{i}, ptr %dest{i}", commit)

    def test_ordered_guards(self):
        ir = abi.emit(10, 6)
        # Byte offsets for the benchmark, computed independently of emit().
        guards = [
            ("count", 0, 64, 1),
            ("unique", 8, 8, 255),
            ("signed", 9, 8, 1),
            ("writable", 10, 8, 1),
            ("executable", 11, 8, 0),
            ("data.len", 88, 64, 48),
            ("ix.len", 10392, 64, 80),
        ]
        self.assert_ordered_guards(ir, guards, optional_signature=True)
        self.assertIn("icmp eq i8 %signed, 1", abi.emit(10, 6, signer=True))

    def assert_ordered_guards(self, ir, guards, optional_signature=False):
        last = ir.index("label %header, label %invalid")
        for field, offset, bits, expected in guards:
            pred = "ule" if optional_signature and field == "signed" else "eq"
            lines = [
                f"%{field}.addr = getelementptr i8, ptr %base, i64 {offset}",
                f"%{field} = load volatile i{bits}, ptr %{field}.addr, align {bits // 8}",
                f"%{field}.ok = icmp {pred} i{bits} %{field}, {expected}",
                f"br i1 %{field}.ok, label %{field}.next, label %invalid",
                f"{field}.next:",
            ]
            for line in lines:
                last = ir.index(line, last) + len(line)
        self.assertGreater(ir.index("%program0.addr ="), last)

    def test_data_and_owner_layout(self):
        for inputs, outputs in ((1, 1), (1, 64), (64, 1), (10, 6), (64, 64)):
            ir = abi.emit(inputs, outputs)
            data = 96
            ix = data + 8 * outputs + 10240 + 8 + 8
            ptr = "getelementptr i8, ptr %base, i64"
            self.assertIn(f"%ix.len.addr = {ptr} {ix - 8}", ir)
            self.assertIn(f"icmp eq i64 %ix.len, {inputs * 8}", ir)
            self.assertIn(f"icmp eq i64 %data.len, {outputs * 8}", ir)
            self.assertIn(f"%in = {ptr} {ix}", ir)
            for i in range(4):
                self.assertIn(f"%program{i}.addr = {ptr} {ix + 8 * (inputs + i)}", ir)
                self.assertIn(f"%owner{i}.addr = {ptr} {48 + 8 * i}", ir)
                self.assertIn(f"icmp eq i64 %owner{i}, %program{i}", ir)
                self.assertLess(ir.index(f"owner{i}.next:"), ir.index("call void @rt_main"))
            self.assertNotIn("inbounds", ir)
            self.assertNotIn("target triple", ir)

    def test_writes_only_after_success(self):
        for n in range(1, 65):
            before, commit = abi.emit(10, n).split("\ncommit:\n")
            self.assertIn(f"%out = alloca [{n} x i64], align 8", before)
            self.assertEqual(before.count("store "), n)
            self.assertEqual(before.count("store volatile i64 0, ptr %word"), n)
            self.assertNotIn("%dest", before)
            self.assertEqual(before.count("call void @rt_main(ptr %out, ptr %in)"), 1)
            self.assertIn("icmp ne i64 %result0, 0", before)
            self.assertIn("br i1 %accepted, label %commit, label %rejected", before)
            dest = re.findall(r"%dest\d+ = getelementptr i8, ptr %base, i64 (\d+)", commit)
            self.assertEqual(list(map(int, dest)), [96 + 8 * i for i in range(n)])
            self.assertEqual(commit.count("store volatile i64 %result"), n)
            self.assertTrue(commit.endswith(
                "  ret i64 0\ninvalid:\n  ret i64 1\nrejected:\n  ret i64 2\n}\n"
            ))

    def test_snapshot_before_call(self):
        for inputs, outputs in ((2, 2), (1, 64), (64, 1)):
            ir = abi.emit(inputs, outputs, signer=True, stateful=True)
            before, after = ir.split("call void @rt_main(ptr %out, ptr %in, ptr %state)")
            self.assertIn("icmp eq i8 %signed, 1", before)
            self.assertIn(f"%state = alloca [{outputs} x i64], align 8", before)
            self.assertIn(f"icmp eq i64 %ix.len, {8 * inputs}", before)
            self.assertIn(f"icmp eq i64 %data.len, {8 * outputs}", before)
            header, snapshot = before.split("owner3.next:")
            self.assertNotIn("%old", header)
            self.assertNotIn("%dest", before)
            self.assertEqual(snapshot.count("load volatile i64"), outputs)
            for i in range(outputs):
                self.assertIn(f"%old{i}.addr = getelementptr i8, ptr %base, i64 {96+8*i}", snapshot)
                self.assertIn(f"%old{i} = load volatile i64, ptr %old{i}.addr", snapshot)
                self.assertIn(f"%snapshot{i} = getelementptr i64, ptr %state, i64 {i}", snapshot)
                self.assertIn(f"store volatile i64 %old{i}, ptr %snapshot{i}", snapshot)
            plain = abi.emit(inputs, outputs, signer=True)
            self.assertNotIn("%state", plain)
            # The output status, rollback and commit path are shared.
            self.assertEqual(after, plain.split("call void @rt_main(ptr %out, ptr %in)")[1])

    def test_counter_vectors(self):
        cases = Path(__file__).with_name("examples") / "counter.txt"
        maximum = (1 << 64) - 1
        statuses = set()
        for line in cases.read_text().splitlines():
            label, *fields = line.split()
            words = list(map(int, fields))
            self.assertTrue(all(0 <= x <= maximum for x in words), label)
            expected, amount, version, old, ok, new = words
            valid = (version, old) == (0, 0) or version == 1
            accepted = valid and old == expected and old + amount <= maximum
            self.assertEqual((ok, new), (1, old + amount) if accepted else (0, 0), label)
            statuses.add(ok)
        self.assertEqual(statuses, {0, 1})

    @unittest.skipUnless(shutil.which("llvm-as"), "llvm-as is optional")
    def test_llvm_syntax(self):
        for inputs, outputs, signer, stateful, accounts in (
            (1, 1, True, False, 1), (10, 6, False, False, 1), (64, 64, True, False, 1),
            (2, 2, True, True, 1), (64, 64, True, True, 1),
            (1, 2, True, True, 2), (3, 4, True, True, 2), (64, 64, True, True, 2),
        ):
            params = "ptr, ptr, ptr" if stateful else "ptr, ptr"
            ir = f"declare void @rt_main({params})\n" + abi.emit(inputs, outputs, signer, stateful, accounts)
            subprocess.run(["llvm-as", "-o", "/dev/null", "-"], input=ir,
                           text=True, check=True)


if __name__ == "__main__":
    unittest.main()
