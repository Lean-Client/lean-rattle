"""Collect native cost in an alternating paired experiment, one child per sample."""
import argparse
import csv
import hashlib
import json
import os
import platform
import random
import statistics
import struct
import subprocess
import sys
from pathlib import Path

from parity import BASE, BINS, ENGINES, VECTORS, cases, verify


def driver(proc):
    def run(name, data):
        proc.stdin.write(struct.pack('<II', ENGINES.index(name), len(data)) + data)
        proc.stdin.flush()
        stats = proc.stdout.read(32)
        if len(stats) != 32:
            raise RuntimeError(f'runner terminated in {name}')
        n, cpu_us, wall_ns, rss_kib = struct.unpack('<4Q', stats)
        if n > 4096 * 48:
            raise ValueError('response too large')
        result = proc.stdout.read(n)
        if len(result) != n:
            raise RuntimeError('short result')
        return result, cpu_us, wall_ns, rss_kib
    return run


def trial(run, name, case, passes):
    buf = (VECTORS / (case + '.bin')).read_bytes()
    target = (VECTORS / (case + '.out')).read_bytes()
    payload = struct.pack('<Q', passes) + buf[8:]
    total = sum(item[0] for item in struct.iter_unpack('<Q', target))
    result, cpu, elapsed, rss = run(name, payload)
    if result != struct.pack('<Q', (total * passes) % 2**64):
        raise RuntimeError(f'checksum failure in {name} {case}')
    return cpu, elapsed, rss


def measure(run, rounds, passes):
    names = cases()[:-1]
    rng = random.Random(2117)
    for name in ENGINES:
        for case in names:
            trial(run, name, case, 8)
    records = []
    for r in range(rounds):
        rng.shuffle(names)
        for j, case in enumerate(names):
            # Vary engine and batch order to avoid bias from runs always going first.
            k = (r+j) % len(ENGINES)
            order = ENGINES[k:] + ENGINES[:k]
            sizes = (4, passes) if r % 2 == 0 else (passes, 4)
            for count in sizes:
                for name in order:
                    cpu, elapsed, rss = trial(run, name, case, count)
                    records.append(dict(round=r+1, op=case, engine=name, passes=count,
                                        cpu_us=cpu, wall_ns=elapsed, peak_kib=rss))
        print('Round', r+1, 'of', rounds, flush=True)
    return records


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--rounds', type=int, default=9)
    cli.add_argument('--passes', type=int, default=512)
    cli.add_argument('--out', type=Path, default=BASE / 'build/measurements')
    split = sys.argv.index('--')
    args = cli.parse_args(sys.argv[1:split])
    if args.rounds < 1 or args.passes < 8:
        cli.error('set rounds >= 1 and passes >= 8')
    with subprocess.Popen(sys.argv[split+1:], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        records = driver(proc)
        ledger = verify(records)
        samples = measure(records, args.rounds, args.passes)
        proc.stdin.close()
        if proc.wait(timeout=15):
            raise RuntimeError('container did not exit normally')
    args.out.mkdir(parents=True, exist_ok=True)
    files = ['kernels.rt','main.rt','lean/Main.lean','tools/runner.c','vectors/oracle.py','vectors/generate.py']
    files.extend(['lean/build.sh','tools/bench.sh','tools/bench.py','tools/container.sh',
                  'tools/build-rattle.sh','tools/parity.py'])
    if 'wide' in ENGINES:
        files.extend(['lean/wide/build.sh','lean/wide/mul_div.c'])
    meta = dict(lean_threads=1, host=next(line.split(':')[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                          if line.startswith('model name')), kernel=platform.release(), cpu=int(os.environ['BENCH_CPU']),
                image=os.environ['BENCH_IMAGE_ID'], compiler=(BASE/'build/compiler.sha256').read_text().strip(),
                rounds=args.rounds, passes=args.passes, python=platform.python_version(),
                binaries={e:dict(bytes=(BASE/'build'/BINS[e]).stat().st_size,
                                 sha256=digest(BASE/'build'/BINS[e])) for e in ENGINES},
                sources={f:digest(BASE/f) for f in files}, vectors=ledger)
    (args.out/'run.json').write_text(json.dumps(meta,indent=2)+'\n')
    with (args.out/'native.csv').open('w',newline='') as out:
        w=csv.DictWriter(out,fieldnames=samples[0],lineterminator='\n')
        w.writeheader()
        w.writerows(samples)
    for case in cases()[:-1]:
        times=[statistics.median([x['cpu_us'] for x in samples if x['op']==case and x['engine']==e
                                  and x['passes']==args.passes]) for e in ENGINES]
        print(case, 'median process CPU (µs)', dict(zip(ENGINES, times)))


if __name__ == '__main__':
    main()
