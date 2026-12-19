"""Build a deterministic report from the captured process measurements."""
import csv
import json
import math
import sys
from pathlib import Path
from statistics import median, quantiles
from xml.sax.saxutils import escape

OPS = [
    'Wallet allowance', 'Receipt claim', 'Input-fee swap', 'Output-fee swap',
    'Add liquidity', 'Remove liquidity', 'Pump purchase', 'Fee schedule',
    'Vesting', 'Vault coverage', 'Rent transition', 'Budget and fee',
    'Leader ranking', 'Block capacity',
]
LABEL = {'lean': 'Lean', 'wide': 'Lean + C', 'rattle': 'Rattle'}
COLORS = {'lean': '#2648ac', 'wide': '#805007', 'rattle': '#007263'}


def read(folder):
    meta = json.loads((folder/'run.json').read_text())
    count, big = meta['rounds'], meta['passes']
    table = {}
    with (folder/'native.csv').open() as fp:
        for row in csv.DictReader(fp):
            key = (int(row['op']), row['engine'], int(row['round']), int(row['passes']))
            if key in table:
                raise ValueError(f'duplicate row {key}')
            table[key] = tuple(int(row[k]) for k in ('cpu_us', 'wall_ns', 'peak_kib'))
    data = {}
    for op in range(1, len(OPS)+1):
        n = meta['vectors'][f'{op:02}']['rows']
        for engine in meta['binaries']:
            long, delta, elapsed, peak = [], [], [], []
            for i in range(1, count+1):
                cpu, wall, rss = table.pop((op, engine, i, big))
                short = table.pop((op, engine, i, 4))[0]
                long.append(cpu * 1000 / (big*n))
                delta.append((cpu-short)*1000 / ((big-4)*n))
                elapsed.append(wall / (big*n))
                peak.append(rss)
            q1, _, q3 = quantiles(long, method='inclusive') if count > 1 else long*3
            data[op, engine] = (median(long), q1, q3, median(delta), median(elapsed), median(peak))
    if table:
        raise ValueError('unexpected rows')
    return meta, data


def chart(folder, data, engines):
    # One common log scale for all native medians. Separate symbols and numeric columns.
    lo = math.floor(math.log10(min(v[0] for v in data.values())))
    hi = math.ceil(math.log10(max(v[0] for v in data.values())))
    def x(v):
        return 225 + (math.log10(v)-lo)*425/(hi-lo)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="970" height="755" viewBox="0 0 970 755" role="img">',
           '<title>Median CPU nanoseconds per decision on Linux</title>',
           '<desc>Log scale, lower is faster. Exact medians and quartiles are in NATIVE.md.</desc>',
           '<rect width="970" height="755" rx="16" fill="#f9fafb"/>']
    def text(x, y, s, size=15, color='#1b293d', weight=400, align='start', mono=False):
        face = 'monospace' if mono else 'Arial, sans-serif'
        svg.append(f'<text x="{x}" y="{y}" font-family="{face}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{align}">{escape(s)}</text>')
    def line(x1, y1, x2, y2, color='#d8dee4', stroke=1):
        svg.append(f'<path d="M{x1:.2f} {y1}L{x2:.2f} {y2}" stroke="{color}" stroke-width="{stroke}"/>')
    def point(e, u, y):
        color = COLORS[e]
        if e == 'lean':
            mark = f'<rect x="{u-5:.2f}" y="{y-5}" width="10" height="10"'
        elif e == 'wide':
            mark = f'<path d="M{u:.2f} {y-6}l6 6 -6 6 -6 -6z"'
        else:
            mark = f'<circle cx="{u:.2f}" cy="{y}" r="5"'
        svg.append(f'{mark} fill="{color}" stroke="#fff" stroke-width="1"/>')
    text(25, 41, 'CPU time per decision', 25, weight=700)
    text(25, 68, 'Median nanoseconds  /  log scale  /  lower is faster', 16, '#506078')
    cols = {'lean': 760, 'wide': 862, 'rattle': 945}
    for e in engines:
        point(e, cols[e]-len(LABEL[e])*8-10, 35)
        text(cols[e], 40, LABEL[e], 15, COLORS[e], 700, 'end')
    for j in range(lo, hi+1):
        u = x(10**j)
        text(round(u), 102, f'{10**j:,}', 13, '#526076', 400, 'middle')
        line(u, 111, u, 682)
    for label, y in [('PROTOCOL', 128), ('VALIDATOR CLIENT', 545)]:
        text(25, y, label, 13, '#536684', 700)
    for op, name in enumerate(OPS, 1):
        y = 154 + (op-1)*38 + (35 if op > 10 else 0)
        text(25, y+5, name)
        vals = {e:data[op,e][0] for e in engines}
        line(x(min(vals.values())), y, x(max(vals.values())), y, '#bcc6d0', 2)
        for e in engines:
            point(e, x(vals[e]), y + ({'wide': 4, 'lean': -4}.get(e, 0) if 'wide' in engines else 0))
            text(cols[e], y+5, f'{vals[e]:,.1f}', 15, COLORS[e], 600, 'end', True)
    line(25, 706, 945, 706)
    note = 'Lean + C replaces one multiply/divide helper. The last six operations never call it.' if 'wide' in engines else 'Host measurements include process startup, decoding, dispatch and checksums.'
    text(25, 733, note, 15, '#526076')
    svg.append('</svg>')
    (folder/'native.svg').write_text('\n'.join(svg)+'\n')


def report(folder):
    meta, data = read(folder)
    engines = [e for e in LABEL if e in meta['binaries']]
    chart(folder, data, engines)
    lines = ['# Native CPU measurements', '', '![Per-operation CPU medians](native.svg)', '',
             f"{meta['host']} · CPU {meta['cpu']} · Linux {meta['kernel']} · Python {meta['python']}",
             '', '[Raw samples](native.csv) · [Hashes and fixture counts](run.json)', '',
             f"Each median uses {meta['rounds']} rounds of {meta['passes']} passes over 1,024 rows. "
             "CPU time includes user and kernel time for one fresh child process per batch. "
             "Divide by decisions per batch for the ns figures. The brackets show the inclusive 25th and 75th percentiles. "
             "The delta column subtracts the four-pass CPU sample from the long sample in the same round "
             "and divides by the additional decisions before taking the median. "
             "This is a sensitivity check for startup and decoding. It retains dispatch and checksum work. "
             "Wall time includes scheduling and the parent’s fork and wait. RSS is the median child peak for long runs.",
             '', '## Executable size', '', '| Build | ELF bytes |', '|---|---:|']
    for e in engines:
        lines.append(f"| {LABEL[e]} | {meta['binaries'][e]['bytes']:,} |")
    lines.extend(['', '## Per-decision times and process memory', '',
                  '| Workload | Build | CPU ns [Q1, Q3] | Delta ns | Wall ns | Peak KiB |',
                  '|---|---|---:|---:|---:|---:|'])
    for op, name in enumerate(OPS, 1):
        for e in engines:
            v, a, b, d, w, ram = data[op, e]
            lines.append(f'| {op}. {name} | {LABEL[e]} | {v:.2f} [{a:.2f}, {b:.2f}] | {d:.2f} | {w:.2f} | {ram:,.0f} |')
    (folder/'NATIVE.md').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    report(Path(sys.argv[1]) if len(sys.argv) > 1 else Path('results'))
