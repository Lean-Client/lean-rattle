"""Check local dependencies without pulling an image or running Rattle."""
import hashlib
import os
from pathlib import Path
from shutil import which
import subprocess

BASE = Path(__file__).resolve().parents[1]
PIN = 'f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0'


def tool_paths():
    return {
        'RATTLE_ROOT': BASE/'.local/rattle',
        'RATTLE_BIN': BASE/'.local/compiler',
        'PLATFORM_TOOLS': Path.home()/'.cache/solana/v1.57/platform-tools',
    }


def resolve():
    for key, default in tool_paths().items():
        os.environ[key] = str(Path(os.environ.get(key) or default).resolve())
    os.environ['RATTLE_SHA256'] = os.environ.get('RATTLE_SHA256') or PIN


def digest(path):
    with open(path, 'rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()


def runtime():
    libs = Path(os.environ['PLATFORM_TOOLS'])/'rust/lib/rustlib/sbpfv3-solana-solana/lib'
    archives = list(libs.glob('libcompiler_builtins-*.rlib'))
    if len(archives) != 1:
        raise ValueError('expected exactly one sbpfv3 compiler_builtins archive')
    return archives[0]


def check():
    checks = {}
    compiler = Path(os.environ['RATTLE_BIN'])
    checks['Rattle compiler with matching SHA-256'] = (compiler.is_file()
        and os.access(compiler, os.X_OK) and digest(compiler) == os.environ['RATTLE_SHA256'])
    checks['Rattle core library'] = (Path(os.environ['RATTLE_ROOT'])/'library/core/src/lib.rt').is_file()
    checks['AVX2 on x86-64 Linux'] = (os.uname().machine == 'x86_64' and
        Path('/proc/cpuinfo').exists() and 'avx2' in Path('/proc/cpuinfo').read_text().split())
    checks['Non-root Docker user'] = os.getuid() != 0
    checks['Locally cached build image'] = bool(which('docker')) and subprocess.run(
        ['docker', 'image', 'inspect', os.environ.get('BENCH_IMAGE') or 'debian:bookworm-slim'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15).returncode == 0
    llvm = Path(os.environ['PLATFORM_TOOLS'])/'llvm/bin'
    for exe in ('clang','ld.lld'):
        checks[f'Solana LLVM {exe}'] = os.access(llvm/exe, os.X_OK)
    try:
        checks['sBPF v3 runtime'] = runtime().is_file()
    except ValueError:
        checks['sBPF v3 runtime'] = False
    checks['Host Cargo for LiteSVM'] = bool(which('cargo'))
    for name, ok in checks.items():
        print('[ok]' if ok else '[missing]', name)
    if not all(checks.values()):
        raise ValueError('see backend/README.md for setup')
    print('The VM runner still requires its locked Cargo packages in the local cache.')
