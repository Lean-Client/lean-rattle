"""Lower the supported Rattle MIR to LLVM for Solana sBPF v3.

Every helper takes a private return slot and returns an i1 indicating success.
An invalid strict operation jumps to a rejection block, including in callees.
Only the loader adapter sees account memory. MIR places must refer to an
active storage scope and can only use checked, typed indexing.
"""
from dataclasses import dataclass

if __package__:
    from . import abi, envelope
    from .mir import Array, Unsupported
else:
    import abi, envelope
    from mir import Array, Unsupported


def require(cond, why):
    if not cond:
        raise Unsupported(why)


def width(t):
    require(t in ('u8','u16','u32','u64','u128','bool'), f'expected integer, got {t}')
    return 1 if t == 'bool' else int(t[1:])


def ll(t):
    if isinstance(t, Array):
        return f'[{t.count} x {ll(t.element)}]'
    return 'i8' if t == 'unit' else f'i{width(t)}'


def check(t, expected):
    require(t == expected, f'expected {expected}, got {t}')


def sym(id_):
    return f'@f_{id_:016x}'


# Only pinned core items with known signatures may cross the crate boundary.
# Values are (type, BinaryOp, Mode). All other foreign calls are errors.
BUILTINS = {
    envelope.item_id(f'core::num::unsigned::arithmetic::impl-{t}::{mode}_{op}'):
        ('u64' if t == 'usize' else t, index, code)
    for t in ('u8', 'u16', 'u32', 'u64', 'u128', 'usize')
    for code, mode in [(1, 'wrapping'), (2, 'saturating')]
    for index, op in enumerate(('add','sub','mul'))
}


for ty in ('u8','u16','u32','u64','u128','usize'):
    for code, name in ((14,'wrapping_shl'),(15,'wrapping_shr')):
        key = envelope.item_id(f'core::num::unsigned::shifts::impl-{ty}::{name}')
        BUILTINS[key] = ('u64' if ty == 'usize' else ty, code, 1)


@dataclass
class Module:
    ir: str
    inputs: int
    outputs: int
    functions: int


class Emitter:
    def __init__(self, fn, funcs, decls):
        self.fn, self.funcs, self.decls = fn, funcs, decls
        self.lines, self.allocas, self.targets = [], [], []
        self.addresses = {}
        self.storage = {}
        self.calls = set()
        self.index = 0
        self.live = True

    def fresh(self, prefix='t'):
        self.index += 1
        return f'{prefix}{self.index}'

    def emit(self, insn):
        self.lines.append('  ' + insn)

    def value(self, insn):
        name = '%' + self.fresh()
        self.emit(f'{name} = {insn}')
        return name

    def label(self, name):
        self.lines.append(name + ':')
        self.live = True

    def jump(self, name):
        if self.live:
            self.emit(f'br label %{name}')
            self.live = False

    def guard(self, valid):
        cont = self.fresh('ok')
        self.emit(f'br i1 {valid}, label %{cont}, label %reject')
        self.label(cont)

    def local(self, n):
        require(0 <= n < len(self.fn.locals), 'invalid local index')
        return self.fn.locals[n]

    def get(self, op, expected=None):
        if op[0] == 'var':
            n = op[1]
            t = self.local(n)
            require(t != 'ptr', 'pointer used as data')
            value = self.value(f'load {ll(t)}, ptr %v{n}')
        else:
            _, t, number = op
            limit = 1 if t == 'unit' else 1 << width(t)
            require(number < limit, f'out of range constant {number}')
            value = str(number)
        if expected is not None:
            check(t, expected)
        return t, value

    def put(self, n, tv):
        t, v = tv
        check(t, self.local(n))
        self.emit(f'store {ll(t)} {v}, ptr %v{n}')

    def place(self, place):
        operand, t, steps = place
        require(operand[0] == 'var' and operand[1] in self.addresses, 'non-stack address')
        ty, p = self.addresses[operand[1]]
        check(t, ty)
        for step in steps:
            require(isinstance(ty, Array), 'index of non-array')
            _, i = self.get(step, 'u64')
            self.guard(self.value(f'icmp ult i64 {i}, {ty.count}'))
            p = self.value(f'getelementptr {ll(ty)}, ptr {p}, i64 0, i64 {i}')
            ty = ty.element
        return ty, p

    def binary(self, op, mode, t, left, right):
        _, a = self.get(left, t)
        rhs, b = self.get(right, None if op in (14,15) else t)
        ty = ll(t)
        bits = width(t)
        if 21 <= op <= 26:
            pred = ('eq','ne','ult','ule','ugt','uge')[op-21]
            return 'bool', self.value(f'icmp {pred} {ty} {a}, {b}')
        require(t != 'bool' or op in (10, 11, 12), 'invalid boolean operation')
        if op in (0,1,2):
            code = ('add','sub','mul')[op]
            if mode == 1:
                return t, self.value(f'{code} {ty} {a}, {b}')
            result = f'{{ {ty}, i1 }}'
            intrinsic = f'@llvm.u{code}.with.overflow.{ty}'
            self.decls.add(f'declare {result} {intrinsic}({ty}, {ty})')
            pair = self.value(f'call {result} {intrinsic}({ty} {a}, {ty} {b})')
            v = self.value(f'extractvalue {result} {pair}, 0')
            overflow = self.value(f'extractvalue {result} {pair}, 1')
            if mode == 0:
                self.guard(self.value(f'xor i1 {overflow}, true'))
            else:
                limit = 0 if op == 1 else -1
                v = self.value(f'select i1 {overflow}, {ty} {limit}, {ty} {v}')
            return t, v
        if op in (3,4):
            self.guard(self.value(f'icmp ne {ty} {b}, 0'))
            code = 'udiv' if op == 3 else 'urem'
        elif op in (5,6):
            cmp = 'ult' if op == 5 else 'ugt'
            pick = self.value(f'icmp {cmp} {ty} {a}, {b}')
            return t, self.value(f'select i1 {pick}, {ty} {a}, {ty} {b}')
        elif op in (14,15):
            # A Rattle shift count can have a different width from its operand.
            # Check before narrowing, otherwise a count like 256 could become 0.
            require(rhs != 'bool', 'non-integer shift count')
            if mode == 0:
                self.guard(self.value(f'icmp ult {ll(rhs)} {b}, {bits}'))
            elif mode == 1:
                b = self.value(f'and {ll(rhs)} {b}, {bits-1}')
            else:
                raise Unsupported('saturating shift')
            if rhs != t:
                cast = 'zext' if width(rhs) < bits else 'trunc'
                b = self.value(f'{cast} {ll(rhs)} {b} to {ty}')
            code = 'shl' if op == 14 else 'lshr'
        else:
            code = {10:'and', 11:'or', 12:'xor'}[op]
        return t, self.value(f'{code} {ty} {a}, {b}')

    def expr(self, r):
        tag = r[0]
        if tag == 'copy':
            return self.get(r[1])
        if tag == 'bin':
            return self.binary(*r[1:])
        if tag == 'not':
            t, a = self.get(r[2], r[1])
            return t, self.value(f'xor {ll(t)} {a}, -1')
        if tag == 'cast':
            _, kind, src, dst, operand = r
            _, a = self.get(operand, src)
            require(dst != 'bool' and not (src == 'bool' and kind == 6), 'invalid bool cast')
            old, new = width(src), width(dst)
            if new == old:
                return dst, a
            if new < old:
                cap = (1 << new) - 1
                if kind == 4:
                    self.guard(self.value(f'icmp ule {ll(src)} {a}, {cap}'))
                elif kind == 6:
                    fits = self.value(f'icmp ule {ll(src)} {a}, {cap}')
                    a = self.value(f'select i1 {fits}, {ll(src)} {a}, {ll(src)} {cap}')
            insn = 'trunc' if new < old else 'zext'
            return dst, self.value(f'{insn} {ll(src)} {a} to {ll(dst)}')
        if tag == 'load':
            t, p = self.place(r[1])
            return t, self.value(f'load {ll(t)}, ptr {p}')
        if tag in ('repeat','build'):
            t = r[1]
            require(isinstance(t, Array), 'only arrays may be constructed')
            if tag == 'repeat':
                require(len(r[2]) == 1, 'unsupported repeat arguments')
                args = r[2] * t.count
            else:
                require(r[2] == 0 and len(r[3]) == t.count, 'invalid array constructor')
                args = r[3]
            v = 'zeroinitializer'
            for i, arg in enumerate(args):
                _, a = self.get(arg, t.element)
                v = self.value(f'insertvalue {ll(t)} {v}, {ll(t.element)} {a}, {i}')
            return t, v
        if tag == 'extract':
            t, a = self.get(r[1])
            require(isinstance(t, Array) and r[2] == 0 and r[3] < t.count, 'invalid extraction')
            return t.element, self.value(f'extractvalue {ll(t)} {a}, {r[3]}')
        raise Unsupported(f'unsupported expression {tag}')

    def call(self, dest, id_, args):
        if id_ not in self.funcs:
            require(id_ in BUILTINS and len(args) == 2, f'unknown external call {id_:#x}')
            ty, op, mode = BUILTINS[id_]
            if op in (14,15):
                rhs = args[1]
                check(self.local(rhs[1]) if rhs[0] == 'var' else rhs[1], 'u32')
            self.put(dest, self.binary(op, mode, ty, *args))
            return
        fn = self.funcs[id_]
        self.calls.add(id_)
        check(fn.result, self.local(dest))
        require(len(args) == len(fn.params), 'call arity')
        typed = [f'ptr %v{dest}']
        for t, arg in zip(fn.params, args):
            _, value = self.get(arg, t)
            typed.append(f'{ll(t)} {value}')
        self.guard(self.value(f'call i1 {sym(id_)}({", ".join(typed)})'))

    def branch(self, s):
        _, operand, yes, no = s
        t, value = self.get(operand)
        end = self.fresh('join')
        other = self.fresh('else')
        if s[0] == 'if':
            check(t, 'bool')
            cases = [(self.fresh('then'), yes)]
            self.emit(f'br i1 {value}, label %{cases[0][0]}, label %{other}')
        else:
            cases = []
            self.emit(f'switch {ll(t)} {value}, label %{other} [')
            seen = set()
            for keys, body in yes:
                label = self.fresh('case')
                for key in keys:
                    require(key not in seen and key < (1 << width(t)), 'bad switch key')
                    self.emit(f'  {ll(t)} {key}, label %{label}')
                    seen.add(key)
                cases.append((label, body))
            self.emit(']')
        for label, body in cases + [(other, no)]:
            self.label(label)
            self.scope(body)
            self.jump(end)
        self.label(end)

    def scope(self, body):
        # Computed addresses are temporary. Only the storage roots themselves
        # can cross a control-flow join, never a branch-dependent alias.
        self.addresses = self.storage.copy()
        for s in body:
            if not self.live:
                break
            tag = s[0]
            if tag == 'set':
                if s[2][0] == 'addr':
                    check(self.local(s[1]), 'ptr')
                    require(s[1] not in self.storage, 'cannot rebind a stack allocation')
                    self.addresses[s[1]] = self.place(s[2][1])
                else:
                    self.put(s[1], self.expr(s[2]))
            elif tag == 'store':
                t, p = self.place(s[1])
                _, v = self.get(s[2], t)
                self.emit(f'store {ll(t)} {v}, ptr {p}')
            elif tag == 'stack':
                _, var, t, nested = s
                check(self.local(var), 'ptr')
                name = '%' + self.fresh('obj')
                self.allocas.append(f'  {name} = alloca {ll(t)}')
                self.emit(f'store {ll(t)} zeroinitializer, ptr {name}')
                require(var not in self.storage, 'stack variable already in use')
                self.storage[var] = t, name
                self.scope(nested)
                self.storage.pop(var)
                self.addresses = self.storage.copy()
            elif tag == 'call':
                self.call(*s[1:])
            elif tag in ('if','switch'):
                self.branch(s)
            elif tag in ('loop','block'):
                target = self.fresh(tag)
                if tag == 'loop':
                    self.jump(target)
                    self.label(target)
                self.targets.append(target)
                self.scope(s[1])
                self.targets.pop()
                self.jump(target)
                if tag == 'block':
                    self.label(target)
            elif tag == 'exit':
                require(s[1] < len(self.targets), 'invalid branch depth')
                self.jump(self.targets[-1-s[1]])
            elif tag == 'ret':
                t, value = self.get(s[1], self.fn.result)
                self.emit(f'store {ll(t)} {value}, ptr %result')
                self.emit('ret i1 true')
                self.live = False
            elif tag in ('abort','unreachable'):
                self.jump('reject')
            else:
                raise Unsupported(f'unsupported statement {tag}')
        self.addresses = self.storage.copy()

    def function(self):
        fn = self.fn
        params = ['ptr %result'] + [f'{ll(t)} %arg{i}' for i,t in enumerate(fn.params)]
        header = f'define internal i1 {sym(fn.id)}({", ".join(params)}) alwaysinline {{'
        for i, t in enumerate(fn.locals):
            if t == 'ptr':
                continue
            self.allocas.append(f'  %v{i} = alloca {ll(t)}')
            init = f'%arg{i}' if i < len(fn.params) else 'zeroinitializer'
            self.emit(f'store {ll(t)} {init}, ptr %v{i}')
        self.scope(fn.body)
        self.jump('reject')
        return '\n'.join([header,'entry:',*self.allocas,*self.lines,'reject:','  ret i1 false','}'])


def lower(funcs, entry='run', signer=False, stateful=False, accounts=1):
    matches = [f for f in funcs.values() if f.name == 'program::' + entry]
    require(len(matches) == 1, f'expected a unique program::{entry}')
    root = matches[0]
    expected = 'fn([u64; N]' + (', [u64; M]' if stateful else '') + ') -> [u64; M]'
    require(len(root.params) == 1 + int(stateful) and
            all(isinstance(t, Array) and t.element == 'u64' for t in (*root.params, root.result))
            and (not stateful or root.params[1] == root.result), 'entry must be ' + expected)
    inputs, outputs = root.params[0].count, root.result.count
    adapter = abi.emit(inputs, outputs, signer, stateful, accounts)
    decls, compiled, active = set(), {}, set()

    def visit(id_):
        if id_ in compiled:
            return
        require(id_ not in active and len(active) < 32, 'recursive or deeply nested call')
        active.add(id_)
        fn = Emitter(funcs[id_], funcs, decls)
        try:
            ir = fn.function()
        except Unsupported as err:
            raise Unsupported(f'{fn.fn.name}: {err}') from err
        for callee in sorted(fn.calls):
            visit(callee)
        active.remove(id_)
        compiled[id_] = ir
    visit(root.id)
    extra = ', ptr %state' if stateful else ''
    read = f'  %prior = load {ll(root.result)}, ptr %state, align 8\n' if stateful else ''
    arg = f', {ll(root.result)} %prior' if stateful else ''
    body = f"""define internal void @rt_main(ptr %out, ptr %in{extra}) alwaysinline {{
entry:
  %input = load {ll(root.params[0])}, ptr %in, align 8
{read}  %ok = call i1 {sym(root.id)}(ptr %out, {ll(root.params[0])} %input{arg})
  br i1 %ok, label %done, label %reject
reject:
  store i64 0, ptr %out, align 8
  br label %done
done:
  ret void
}}"""
    parts = ['target datalayout = "e-m:e-p:64:64-i64:64-n32:64-S128"',
             'target triple = "sbf"', *sorted(decls), *compiled.values(), body, adapter]
    return Module('\n\n'.join(parts), inputs, outputs, len(compiled))
