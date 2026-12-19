"""Check published data and tables offline, with only Python's standard library."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import statistics
import tempfile

from summarize import report

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'results'


def check(ok, what):
    if not ok:
        raise ValueError(what)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


measured = json.loads((DATA/'run.json').read_text())
for name, sha in measured['sources'].items():
    check(digest(ROOT/name) == sha, name)
for name, v in measured['vectors'].items():
    for ext, field in [('bin', 'input_sha256'), ('out', 'output_sha256')]:
        path = ROOT/'build/vectors'/f'{name}.{ext}'
        check(digest(path) == v[field], path)
print('Source files and all generated fixture hashes agree.')

for run in (DATA, DATA/'pair', DATA/'default-runtime'):
    meta = json.loads((run/'run.json').read_text())
    check(measured['vectors'] == meta['vectors'], run)
    for engine, binary in meta['binaries'].items():
        check(measured['binaries'][engine] == binary, (run, engine))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name in ('native.csv', 'run.json'):
            shutil.copyfile(run/name, tmp/name)
        report(tmp)
        for name in ('native.svg', 'NATIVE.md'):
            check((run/name).read_bytes() == (tmp/name).read_bytes(), run/name)
    print(f'{run.relative_to(ROOT)} matches the raw CSV.')

table = (ROOT/'sbf/RESULTS.md').read_text()
check(digest(DATA/'sbf.tsv') in table, 'Solana sample hash')
with (DATA/'sbf.tsv').open() as fp:
    rows = list(csv.DictReader(fp, delimiter='\t'))
check(len(rows) == 1840 and sum(r['accepted'] == '0' for r in rows) == 552,
      'Solana counts')
for op in range(1, 11):
    samples = [r for r in rows if r['op'] == str(op) and r['case'].startswith('sample-')]
    check(len(samples) == 64, op)
    cells = next(line for line in table.splitlines() if line.startswith(f'| {op}. ')).split('|')
    for i, column in enumerate(('lean_cu', 'shared_rust_cu')):
        values = [int(r[column]) for r in samples]
        check(float(cells[i+2].replace(',', '')) == statistics.median(values), (op, column))
        check(cells[i+4].strip() == f'{min(values):,}–{max(values):,}', (op, column))
print('All ten pairs of Solana medians and ranges agree with the exported rows.')
