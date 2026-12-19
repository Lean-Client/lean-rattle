"""Rebuild the README figure from the matched LiteSVM sample rows."""
import argparse
import csv
from pathlib import Path
from statistics import median
from xml.sax.saxutils import escape

from replay import NAMES

DATA = Path(__file__).resolve().parent / "results"
SERIES = [
    ("lean_cu", "Lean", "#395bb1"),
    ("shared_rust_cu", "Rust", "#9d4f1d"),
    ("rattle_cu", "Rattle", "#007569"),
]


def medians():
    with (DATA / "comparison.tsv").open() as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    for op, name in enumerate(NAMES[:10], 1):
        sample = [r for r in rows if int(r["op"]) == op and r["case"].startswith("sample-")]
        if (len(sample) != 64 or any(r["accepted"] != "1" for r in sample)
                or {r["case"] for r in sample} != {f"sample-{i:02}" for i in range(1, 65)}):
            raise ValueError(f"incomplete samples for {name}")
        yield name, [median(int(r[col]) for r in sample) for col, _, _ in SERIES]


def render():
    data = sorted(medians(), key=lambda pair: max(pair[1]), reverse=True)
    ceiling = 1000 * ((int(max(max(v) for _, v in data)) + 999) // 1000)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 578" width="1024" height="578" role="img">',
           '<title>Median Solana compute units per instruction by build</title>',
           '<desc>64 matched successful inputs per operation. See REPORT.md for ranges.</desc>',
           '<rect width="1024" height="578" rx="12" fill="#f7f9fc"/>']

    def text(x, y, label, size=16, ink="#192d43", weight=400, align="start", font="Arial, sans-serif"):
        out.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{align}" fill="{ink}">{escape(label)}</text>')

    text(28, 39, "Solana compute units per instruction", 25, weight=700)
    text(28, 66, "Median of 64 matched inputs per operation in LiteSVM", 17, "#475f77")
    text(995, 39, "sBPF v3", 16, "#475f77", 600, "end", "monospace")
    text(28, 108, "Operation", 16, "#475f77", 600)
    for i, (_, name, color) in enumerate(SERIES):
        x = 786 + i * 103
        text(x, 108, name, 17, color, 700, "end")
        out.append(f'<rect x="{x - len(name)*9 - 20}" y="96" width="10" height="10" rx="2" fill="{color}"/>')
    for mark in range(0, ceiling+1, 1000):
        x = 204 + 460*mark/ceiling
        text(x, 108, f"{mark:,}", 14, "#475f77", align="middle")
        out.append(f'<path d="M{x} 120V550" stroke="#d8e0eb"/>')
    for j, (name, values) in enumerate(data):
        y = 142 + 43*j
        out.append(f'<path d="M28 {y-22}H996" stroke="#e0e6ee"/>')
        text(28, y+5, name, 17, weight=500)
        for i, (value, (_, _, color)) in enumerate(zip(values, SERIES)):
            length = value*460/ceiling
            out.append(f'<rect x="204" y="{y-12+i*9}" width="{length:.3f}" height="6" rx="2" fill="{color}"/>')
            label = f"{value:,.1f}".removesuffix(".0")
            text(786+i*103, y+5, label, 17, color, 600, "end", "monospace")
    return "\n".join(out+["</svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    dest = DATA / "compute.svg"
    if parser.parse_args().check:
        if dest.read_text() != render():
            raise SystemExit("Refresh the figure with python3 -B backend/chart.py")
    else:
        dest.write_text(render())
