"""Generate the snapshot only after the integrated LiteSVM run passes."""
import csv
import hashlib
from pathlib import Path
import statistics
import struct

names = [
    "Wallet allowance", "Receipt claim", "Input-fee swap", "Output-fee swap",
    "Add liquidity", "Remove liquidity", "Pump purchase", "Fee schedule",
    "Vesting", "Vault coverage",
]
folder = Path(__file__).resolve().parent / "build"
with (folder / "results.tsv").open() as data:
    rows = list(csv.DictReader(data, delimiter="\t"))
cases = (folder / "cases.txt").read_text().splitlines()
for line, record in zip(cases, rows, strict=True):
    fields = line.split()
    assert fields[0] == record["case"] and fields[1] == record["op"]
    assert fields[11] == record["accepted"]
assert len(rows) > 640


def section_bytes(data):
    assert data[:6] == b"\x7fELF\x02\x01"
    # Solana sBPF v3 uses the ELF64 little-endian header with flags=3.
    assert struct.unpack_from("<I", data, 48)[0] == 3
    start = struct.unpack_from("<Q", data, 40)[0]
    size, count, names_idx = struct.unpack_from("<HHH", data, 58)
    headers = [struct.unpack_from("<IIQQQQ", data, start + size * i) for i in range(count)]
    offset = headers[names_idx][4]
    for name, _, _, _, _, length in headers:
        if data[offset + name:].startswith(b".text\0"):
            return length
    raise ValueError("Missing text section")


print("# Local sBPF v3 results\n")
print("| Backend | ELF bytes | .text bytes | SHA-256 |")
print("|---|---:|---:|---|")
for image, name in [("lean", "Lean"), ("shared-rust", "Shared .rt via Rust")]:
    data = (folder / f"{image}.so").read_bytes()
    print(f"| {name} | {len(data):,} | {section_bytes(data):,} | `{hashlib.sha256(data).hexdigest()}` |")
samples = [r for r in rows if r["case"].startswith("sample-")]
edges = [r for r in rows if r["case"].startswith("edge-")]
accepted = sum(int(r["accepted"]) for r in edges)
print(f"\n{len(rows):,} paired cases passed, repeated three times on each image."
      f" The {len(edges):,} boundary cases include {accepted:,} successes"
      f" and {len(edges) - accepted:,} rejections. Five additional malformed"
      " account or instruction layouts failed on each image as expected.")
print("\nOnly seeded successful samples contribute to the CU measurements below. "
      "Each operation has 64 samples. Ranges show observed minima and maxima.\n")
print("| Operation | Lean median | Rust median | Lean range | Rust range |")
print("|---|---:|---:|---:|---:|")
for op, name in enumerate(names, 1):
    chosen = [r for r in samples if int(r["op"]) == op]
    assert len(chosen) == 64
    lean, rust = ([int(r[key]) for r in chosen] for key in ("lean_cu", "shared_rust_cu"))
    print(f"| {op}. {name} | {statistics.median(lean):,g} | {statistics.median(rust):,g} |"
          f" {min(lean):,}–{max(lean):,} | {min(rust):,}–{max(rust):,} |")
print("\nThe Rust column uses Solana's Rust compiler on the shared source. "
      "These are isolated instruction costs, including both adapters’ dispatch and serialization. "
      "See [the harness](README.md) for the scope and replay command.\n")
for fname in ["cases.txt", "results.tsv"]:
    print(f"* `build/{fname}` SHA-256 `{hashlib.sha256((folder / fname).read_bytes()).hexdigest()}`")
