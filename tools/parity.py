"""Check full result rows and repeated checksums via the container runner."""
import hashlib
import os
from pathlib import Path
import struct

BASE = Path(__file__).resolve().parents[1]
VECTORS = BASE / 'build/vectors'
BINS = {'lean': 'lean-native', 'rattle': 'rattle-native'}
if os.getenv('WITH_WIDE') == '1':
    BINS['wide'] = 'lean-wide'
ENGINES = tuple(BINS)


def cases():
    return [f'{i:02}' for i in range(1, 15)] + ['edge']


def verify(run):
    ledger = {}
    for case in cases():
        src = (VECTORS / (case + '.bin')).read_bytes()
        target = (VECTORS / (case + '.out')).read_bytes()
        passes, n = struct.unpack_from('<QQ', src)
        if passes != 1 or len(src) != 16 + n * 80 or len(target) != n * 48:
            raise ValueError('Bad fixture ' + case)
        total = sum(v[0] for v in struct.iter_unpack('<Q', target))
        for count in (1, 7):
            test = struct.pack('<Q', count) + src[8:]
            expected = target if count == 1 else struct.pack('<Q', (count * total) % 2**64)
            for name in ENGINES:
                result, _, _, _ = run(name, test)
                if result != expected:
                    k = next((j for j,(x,y) in enumerate(zip(result,expected)) if x!=y),min(len(result),len(expected)))
                    raise ValueError(f'{name} {case} pass count {count} first mismatch at byte {k} row {k//48}')
        ledger[case] = dict(rows=n, accepted=sum(x[0] for x in struct.iter_unpack('<6Q',target)),
                            input_sha256=hashlib.sha256(src).hexdigest(), output_sha256=hashlib.sha256(target).hexdigest())
    print(sum(x['rows'] for x in ledger.values()), 'rows and all checksums agree for all executables', flush=True)
    return ledger
