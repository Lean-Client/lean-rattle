"""Check failure modes and semantics independently of the Rattle installation."""
from dataclasses import replace
import unittest

from backend import envelope, lower, mir
from backend.test_envelope import GOLDEN


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.functions = mir.decode(envelope.unpack(GOLDEN))
        self.fn = next(iter(self.functions.values()))

    def test_packed_coverage(self):
        i, name, raw = envelope.unpack(GOLDEN)[0]
        for size in range(len(raw)):
            with self.assertRaises(mir.Unsupported):
                mir.decode([(i, name, raw[:size])])
        with self.assertRaises(mir.Unsupported):
            mir.decode([(i, name, raw+b'x')])
        with self.assertRaises(mir.Unsupported):
            mir.decode([(i, name, b'\x01')])

    def test_lowering(self):
        module = lower.lower(self.functions)
        self.assertEqual((module.inputs,module.outputs,module.functions), (1,1,1))
        self.assertIn('llvm.uadd.with.overflow.i64', module.ir)
        self.assertIn('icmp ult i64', module.ir)
        self.assertIn('define i64 @entrypoint', module.ir)
        self.assertNotIn(' inbounds ', module.ir)
        self.assertEqual(module.ir, lower.lower(self.functions).ir)

    def test_entry_validation(self):
        with self.assertRaises(mir.Unsupported):
            lower.lower(self.functions, 'missing')
        with self.assertRaises(mir.Unsupported):
            lower.lower(self.functions, stateful=True)
        with self.assertRaises(mir.Unsupported):
            lower.lower({self.fn.id: replace(self.fn, result='u64')})

    def test_bad_body(self):
        for instruction in [
            ('exit', 1),
            ('ret', ('var', 100000)),
            ('call', 0, 0, []),
            ('call', 0, self.fn.id, [('var', 0)]),
            ('set', 3, ('load', (('var', 1), 'u64', []))),
            ('set', 3, ('cast', 4, 'u64', 'bool', ('imm','u64', 5))),
            ('set', 3, ('copy', ('imm', 'u64', 1 << 64))),
        ]:
            with self.subTest(instruction=instruction), self.assertRaises(mir.Unsupported):
                lower.lower({self.fn.id: replace(self.fn, body=[instruction])})

    def test_branch_pointer_cannot_escape(self):
        array = self.fn.result
        address = ('addr', (('var',1), array, [('imm','u64',0)]))
        body = [('stack', 1, array, [
            ('if', ('imm','bool',1), [('set',12,address)], []),
            ('set',3, ('load', (('var',12),'u64',[]))),
        ])]
        with self.assertRaisesRegex(mir.Unsupported, 'non-stack address'):
            lower.lower({self.fn.id: replace(self.fn, body=body)})

    def test_shift_check_uses_original_width(self):
        e = lower.Emitter(self.fn, self.functions, set())
        e.binary(14, 0, 'u8', ('imm','u8',1), ('imm','u64',256))
        ir = '\n'.join(e.lines)
        self.assertLess(ir.index('icmp ult i64 256, 8'), ir.index('trunc i64 256 to i8'))

    def test_reject_extra_bounds_and_signed_types(self):
        for encoded in (b'\x06\x05', b'\x07', b'\x09\x00'):
            with self.assertRaises(mir.Unsupported):
                mir.Reader(encoded).ty()


if __name__ == '__main__':
    unittest.main()
