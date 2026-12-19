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
        last = ir.index("label %header, label %invalid")
        for field, offset, bits, expected in guards:
            pred = "ule" if field == "signed" else "eq"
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
        self.assertIn("icmp eq i8 %signed, 1", abi.emit(10, 6, signer=True))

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
        for inputs, outputs, signer, stateful in (
            (1, 1, True, False), (10, 6, False, False), (64, 64, True, False),
            (2, 2, True, True), (64, 64, True, True),
        ):
            params = "ptr, ptr, ptr" if stateful else "ptr, ptr"
            ir = f"declare void @rt_main({params})\n" + abi.emit(inputs, outputs, signer, stateful)
            subprocess.run(["llvm-as", "-o", "/dev/null", "-"], input=ir,
                           text=True, check=True)


if __name__ == "__main__":
    unittest.main()
