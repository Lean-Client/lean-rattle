"""Bounded decoder for packed, monomorphic Rattle MIR functions at 3237c1496.

Tags follow compiler/mir/src/{item,ty,operator,rvalue,body}.rt. All reads
are sequential. A new variant, trailing field or type never silently falls
back to a default operation.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Array:
    element: object
    count: int


@dataclass
class Function:
    id: int
    name: str
    params: list
    result: object
    locals: list
    body: list


class Unsupported(ValueError):
    pass


class Reader:
    def __init__(self, blob):
        self.buf = blob
        self.pos = 0
        self.terms = []

    def fail(self, what):
        raise Unsupported(f'{what} at packed byte {self.pos}')

    def read(self, length=1):
        start = self.pos
        self.pos += length
        if self.pos > len(self.buf):
            self.fail('truncated function')
        return int.from_bytes(self.buf[start:self.pos], 'little')

    def index(self):
        value = self.read()
        return self.read(4) if value == 255 else value

    def wide(self):
        tag = self.read()
        if tag in (0, 1, 2):
            return self.index() if tag == 0 else self.read(tag * 8)
        self.fail('unknown wide constant')

    def seq(self, element):
        count = self.index()
        if count == 0:
            return []
        size = self.read(4)
        end = self.pos + size
        if count > 65537 or end > len(self.buf):
            self.fail('list exceeds bounds')
        items = [element() for _ in range(count-1)]
        if self.pos != end:
            self.fail(f'list length mismatch, expected end {end}')
        return items

    def empty(self):
        if self.index() != 0:
            self.fail('unexpected generic arguments')

    def ty(self):
        tag = self.read()
        if tag in (0, 1, 2, 4, 5):
            return {0:'unit', 1:'bool', 2:'u64', 4:'ptr', 5:'ptr'}[tag]
        if tag == 6:
            width = self.read()
            if width <= 4:
                return f'u{8 << width}'
            self.fail('signed integers')
        if tag == 9:
            n = self.index()
            if n >= len(self.terms) or isinstance(self.terms[n], int):
                self.fail(f'invalid type index {n}')
            return self.terms[n]
        self.fail(f'unsupported type {tag}')

    def term(self):
        tag = self.read()
        if tag == 0:
            result = self.ty()
        elif tag == 5:
            result = self.read(8)
        elif tag == 1:
            result = Array(self.ty(), self.read(8))
        elif tag == 6:
            elem, n = self.index(), self.index()
            if max(elem, n) >= len(self.terms) or not isinstance(self.terms[n], int):
                self.fail('unresolved array length')
            result = Array(self.terms[elem], self.terms[n])
        else:
            self.fail(f'type term {tag}')
        if isinstance(result, Array) and (not 1 <= result.count <= 256 or
                result.element not in ('u8','u16','u32','u64','u128','bool')):
            self.fail('unsupported fixed array shape')
        self.terms.append(result)
        return result

    def operand(self):
        tag = self.read()
        if tag == 0:
            return ('var', self.index())
        if tag in (1, 2):
            return ('imm', self.ty(), self.read(8) if tag == 1 else self.wide())
        self.fail(f'operand {tag}')

    def projection(self):
        tag = self.read()
        if tag == 1:
            return self.operand()
        self.fail(f'place projection {tag}')

    def place(self):
        return self.operand(), self.ty(), self.seq(self.projection)

    def rvalue(self):
        tag = self.read()
        if tag == 0:
            return 'copy', self.operand()
        if tag == 1:
            op = self.read()
            if op != 1:
                self.fail(f'unary operator {op}')
            return 'not', self.ty(), self.operand()
        if tag == 2:
            op = self.read()
            mode = self.read() if op < 9 or op in (14, 15) else 0
            if mode > 2 or op not in (*range(7), 10, 11, 12, 14, 15, *range(21, 27)):
                self.fail(f'binary operator {op} mode {mode}')
            return 'bin', op, mode, self.ty(), self.operand(), self.operand()
        if tag in (4, 5, 6):
            return 'cast', tag, self.ty(), self.ty(), self.operand()
        if tag == 10:
            return 'build', self.ty(), self.index(), self.seq(self.operand)
        if tag == 11:
            return 'extract', self.operand(), self.index(), self.index()
        if tag in (13, 14):
            return ('load' if tag == 13 else 'addr'), self.place()
        if tag == 27:
            intrinsic = self.read()
            if intrinsic == 4:
                return 'repeat', self.ty(), self.seq(self.operand)
            self.fail(f'intrinsic {intrinsic}')
        self.fail(f'rvalue {tag}')

    def body(self, depth=0):
        if depth > 80:
            self.fail('block nesting limit')
        def nested():
            return self.body(depth+1)

        def statement():
            tag = self.read()
            if tag == 0:
                return 'set', self.index(), self.rvalue()
            if tag == 1:
                return 'store', self.place(), self.operand()
            if tag == 4:
                dest = self.index()
                if self.read() != 0:
                    self.fail('indirect or trait call')
                fn = self.read(8)
                self.empty()
                return 'call', dest, fn, self.seq(self.operand)
            if tag == 6:
                return 'stack', self.index(), self.ty(), nested()
            if tag == 8:
                return 'if', self.operand(), nested(), nested()
            if tag == 9:
                return 'switch', self.operand(), self.seq(lambda:(self.seq(self.wide),nested())), nested()
            if tag in (10, 11):
                return ('block' if tag == 10 else 'loop'), nested()
            if tag == 12:
                return 'exit', self.index()
            if tag == 13:
                return 'ret', self.operand()
            if tag == 15:
                return 'abort', self.read()
            if tag == 16:
                return ('unreachable',)
            self.fail(f'statement {tag}')
        return self.seq(statement)

    def parse(self, id_, name):
        if self.index():
            self.fail('generic function')
        self.seq(self.term)
        params, result = self.seq(self.ty), self.ty()
        variables = self.seq(self.ty)
        if self.read() != 0:
            self.fail('resumable function')
        body = self.body()
        if self.pos != len(self.buf):
            self.fail('trailing function data')
        return Function(id_, name, params, result, params+variables, body)


def decode(records):
    result = {}
    for id_, name, blob in records:
        if id_ in result:
            raise Unsupported('duplicate function ID')
        try:
            result[id_] = Reader(blob).parse(id_, name)
        except Unsupported as err:
            raise Unsupported(f'{name}: {err}') from err
    return result
