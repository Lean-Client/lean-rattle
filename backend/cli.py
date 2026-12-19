"""Developer commands for Rattle programs and the offline test VM."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import doctor
from envelope import unpack
from lower import lower
from mir import decode


def sha(data):
    return hashlib.sha256(data).hexdigest()


def options():
    p = argparse.ArgumentParser(prog='rattle-sbf', description=__doc__)
    p.add_argument('--version', action='version', version='rattle-sbf 0.2.0 (experimental, sbpfv3)')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('doctor', help='check offline prerequisites')
    for command, purpose in [('check', 'typecheck and lower to LLVM IR'),
                             ('build', 'link and inspect a Solana ELF'),
                             ('test', 'compile and test fixtures in LiteSVM')]:
        c = sub.add_parser(command, help=purpose)
        c.add_argument('source', type=Path, help='one root .rt file')
        c.add_argument('--module', type=Path, action='append', default=[],
                       help='additional named .rt source for mod declarations (repeatable)')
        c.add_argument('--entry', default='run', help='function in this crate (default run)')
        c.add_argument('--signer', action='store_true', help='require the result account to sign')
        c.add_argument('--stateful', action='store_true', help='pass existing state as the second argument and require signing')
        c.add_argument('--accounts', type=int, choices=(1, 2), default=1,
                       help='use 2 for equally sized signed state accounts (implies --stateful)')
        c.add_argument('--emit-ir', action='store_true', help='also write .mir and .ll alongside output')
        c.add_argument('-o', '--output', type=Path, help='output .so (default build/<source>.so)')
        if command == 'test':
            c.add_argument('fixtures', help='test rows or - for stdin')
    inspect = sub.add_parser('inspect', help='check static ELF layout and print its size and hash')
    inspect.add_argument('image', type=Path)
    return p.parse_args()


def save(path, data):
    # A failed compiler or linker never publishes a partial file.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def command(args):
    doctor.resolve()
    if args.cmd == 'doctor':
        return doctor.check()
    if args.cmd == 'inspect':
        subprocess.run([sys.executable, '-IB', HERE/'link/check.py', args.image], check=True)
        data = args.image.read_bytes()
        print(json.dumps(dict(target='sbpfv3', bytes=len(data), sha256=sha(data)), indent=2))
        return
    stateful = args.stateful or args.accounts == 2
    signer = args.signer or stateful
    src = args.source
    if src.suffix != '.rt' or not src.is_file() or src.stat().st_size > 1024**2:
        raise ValueError('expected one .rt source file of at most 1 MiB')
    dest = args.output or Path('build')/(src.stem + '.so')
    if dest.suffix != '.so':
        raise ValueError('output should end in .so')
    if args.cmd == 'test' and args.fixtures != '-':
        if not Path(args.fixtures).is_file():
            raise ValueError('missing fixture file')
        if any(dest.with_suffix(s).resolve() == Path(args.fixtures).resolve()
               for s in ('.so','.mir','.ll','.json')):
            raise ValueError('output overlaps fixture file')
    sources = {'lib.rt': src.read_bytes()}
    for mod in args.module:
        if mod.name in sources or mod.suffix != '.rt' or not mod.stem.isidentifier() or not mod.is_file():
            raise ValueError('expected distinct .rt modules, identified by filename')
        if mod.stat().st_size + sum(map(len, sources.values())) > 1024**2 or len(sources) >= 32:
            raise ValueError('at most 32 source files and 1 MiB per crate')
        sources[mod.name] = mod.read_bytes()
    with tempfile.TemporaryDirectory(prefix='rattle-sbf-') as directory:
        work = Path(directory)
        source_dir = work/'source'
        source_dir.mkdir()
        for name, content in sources.items():
            (source_dir/name).write_bytes(content)
        mir = subprocess.check_output([HERE/'frontend.sh', source_dir], timeout=180)
        if len(mir) > 8*1024**2:
            raise ValueError('MIR exceeds 8 MiB')
        functions = decode(unpack(mir))
        module = lower(functions, args.entry, signer, stateful, args.accounts)
        llvm = module.ir.encode()
        layout = dict(inputs=module.inputs, outputs=module.outputs,
                      signer=signer, stateful=stateful)
        if args.accounts == 2:
            layout["accounts"] = 2
        if args.cmd != 'check':
            (work/'program.ll').write_bytes(llvm)
            subprocess.run([HERE/'link/build.sh', work/'program.ll', work/'program.so'],
                           check=True, timeout=180)
            image = (work/'program.so').read_bytes()
            if args.cmd == 'test':
                vm = [HERE/'vm/run.sh', work/'program.so', str(module.inputs), str(module.outputs)]
                if signer:
                    vm.append('--signer')
                if stateful:
                    vm.append('--stateful')
                if args.accounts == 2:
                    vm.extend(['--accounts','2'])
                if args.fixtures == '-':
                    subprocess.run(vm, check=True)
                else:
                    with open(args.fixtures, 'rb') as f:
                        subprocess.run(vm, stdin=f, check=True)
            pin = Path(os.environ.get('RATTLE_BIN') or ROOT/'.local/compiler')
            info = dict(target='sbpfv3', entry=args.entry, abi=layout, functions=module.functions,
                        bytes=len(image), sha256=sha(image), source_sha256=sha(sources['lib.rt']),
                        modules={n:sha(data) for n, data in sources.items() if n != 'lib.rt'},
                        runtime_sha256=doctor.digest(doctor.runtime()),
                        mir_sha256=sha(mir), llvm_sha256=sha(llvm), compiler_sha256=doctor.digest(pin))
            dest.parent.mkdir(parents=True, exist_ok=True)
            save(dest, image)
            save(dest.with_suffix('.json'), (json.dumps(info, indent=2)+'\n').encode())
            print(f'{dest}: {len(image):,} bytes, SHA-256 {sha(image)}', file=sys.stderr)
        if args.emit_ir:
            dest.parent.mkdir(parents=True, exist_ok=True)
            save(dest.with_suffix('.mir'), mir)
            save(dest.with_suffix('.ll'), llvm)
        print(f'{module.functions} functions, {module.inputs} input and {module.outputs} output words, '
              f'signer={signer}, stateful={stateful}, accounts={args.accounts}', file=sys.stderr)


if __name__ == '__main__':
    try:
        command(options())
    except (OSError, ValueError, subprocess.SubprocessError, RecursionError) as err:
        sys.exit(f'rattle-sbf: {err}')
