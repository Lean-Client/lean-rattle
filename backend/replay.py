"""Replay the historical comparison and complete portable corpus in LiteSVM."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from struct import Struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HEADER, ROW, RESULT = Struct("<2Q"), Struct("<10Q"), Struct("<6Q")
VM_HEADER = "op\tcase\taccepted\tcu"
PAIR_HEADER = "op\tcase\taccepted\tlean_cu\tshared_rust_cu"
NAMES = (
    "Wallet allowance", "Receipt claim", "Input-fee swap", "Output-fee swap",
    "Add liquidity", "Remove liquidity", "Pump purchase", "Fee schedule",
    "Vesting", "Vault coverage", "Rent transition", "Compute budget and fee",
    "Cost and priority", "Block capacity",
)


def ensure(valid, message):
    if not valid:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_units(accepted, value):
    if accepted == "1":
        ensure(value.isdecimal() and int(value) > 0, "Missing successful CU measurement")
    else:
        ensure(accepted == "0" and value == "-", "Unexpected rejection measurement")


def baseline():
    """Bind every imported measurement to the exact historical fixture stream."""
    data = subprocess.check_output([sys.executable, "-B", ROOT / "sbf/cases.py"], cwd=ROOT)
    table = (ROOT / "results/sbf.tsv").read_bytes()
    previous = (ROOT / "sbf/RESULTS.md").read_text()
    for name, raw in (("cases.txt", data), ("results.tsv", table)):
        ensure(f"`build/{name}` SHA-256 `{sha(raw)}`" in previous,
               f"{name} differs from the paired sBPF snapshot")
    header, *lines = table.decode("ascii").splitlines()
    ensure(header == PAIR_HEADER and len(lines) == 1840, "Unexpected paired sBPF table")
    pairs = []
    for case, line in zip(data.decode("ascii").splitlines(), lines, strict=True):
        fields = case.split()
        op, label, status, lean, rust = line.split("\t")
        ensure(len(fields) == 17 and (fields[1], fields[0], fields[11]) == (op, label, status),
               f"Baseline mismatch for {op} {label}")
        check_units(status, lean)
        check_units(status, rust)
        pairs.append((op, label, status, lean, rust))
    return pairs, data


def portable(paired):
    """Read the portable corpus and verify overlap with the paired cases."""
    folder = ROOT / "build/vectors"
    manifest = json.loads((ROOT / "results/run.json").read_bytes())["vectors"]
    overlap = [line.split()[1:] for line in paired.splitlines() if line.startswith(b"sample-")]
    ensure(len(overlap) == 640, "Expected 640 shared successful samples")
    fixtures = []
    for name in [f"{op:02}" for op in range(1, 15)] + ["edge"]:
        inputs = (folder / (name + ".bin")).read_bytes()
        outputs = (folder / (name + ".out")).read_bytes()
        count = 4096 if name == "edge" else 1024
        ensure(HEADER.unpack_from(inputs) == (1, count)
               and len(inputs) == HEADER.size + ROW.size * count
               and len(outputs) == RESULT.size * count, "Malformed batch " + name)
        rows = ROW.iter_unpack(inputs[HEADER.size:])
        accepted = 0
        for i, (args, answer) in enumerate(zip(rows, RESULT.iter_unpack(outputs), strict=True), 1):
            ensure(answer[0] == 1 or not any(answer), "Invalid oracle status")
            accepted += answer[0]
            fields = (f"{name}-{i:04}", *args, *answer)
            line = " ".join(map(str, fields)) + "\n"
            if name != "edge" and int(name) <= 10 and i <= 64:
                index = (int(name) - 1) * 64 + i - 1
                ensure(overlap[index] == line.encode("ascii").split()[1:],
                       f"Shared fixture mismatch at {fields[0]}")
            fixtures.append(line)
        expected = dict(rows=count, accepted=accepted, input_sha256=sha(inputs),
                        output_sha256=sha(outputs))
        ensure(manifest[name] == expected, f"Batch {name} differs from results/run.json")
    return "".join(fixtures).encode("ascii")


def simulate(image, fixtures):
    # One isolated runner per corpus. Discard its entire stdout on failure.
    raw = subprocess.check_output([ROOT / "backend/vm/run.sh", image, "10", "6"],
                                  cwd=ROOT, input=fixtures)
    header, *lines = raw.decode("ascii").splitlines()
    ensure(header == VM_HEADER, "Unexpected LiteSVM output schema")
    records = []
    seen = set()
    for case, line in zip(fixtures.decode("ascii").splitlines(), lines, strict=True):
        op, label, status, units = line.split("\t")
        fields = case.split()
        ensure((op, label, status) == (fields[1], fields[0], fields[11]),
               f"LiteSVM returned unexpected result for {fields[0]}")
        ensure((op, label) not in seen, f"Duplicate case {op} {label}")
        seen.add((op, label))
        check_units(status, units)
        records.append((op, label, status, units))
    return records, raw


def table_for(pairs, measured):
    merged = []
    for base, result in zip(pairs, measured, strict=True):
        ensure(base[:3] == result[:3], "Comparison row mismatch")
        merged.append((*base, result[3]))
    header = PAIR_HEADER + "\trattle_cu\n"
    return merged, (header + "".join("\t".join(row) + "\n" for row in merged)).encode("ascii")


def distribution(rows, index):
    ensure(len(rows) == 64 and all(row[2] == "1" for row in rows), "Missing successful samples")
    values = [int(row[index]) for row in rows]
    mid = median(values)
    if mid.is_integer():
        mid = int(mid)
    return f"{mid:,} ({min(values):,}–{max(values):,})"


def report(elf, comparison, full, pairs, rows):
    paired_ok = sum(r[2] == "1" for r in pairs)
    all_ok = sum(r[2] == "1" for r in rows)
    lines = [
        "# Rattle MIR to Solana replay",
        "",
        f"The Rattle ELF matched the oracle on all {len(rows):,} portable cases, including "
        f"{all_ok:,} successes and {len(rows) - all_ok:,} expected rejections. It also matched "
        f"the {len(pairs):,} paired cases ({paired_ok:,} successes and "
        f"{len(pairs) - paired_ok:,} expected rejections). These suites overlap.",
        "",
        "LiteSVM ran each case three times from the same initial state. The runner required "
        "identical compute units (CU), exact output bytes and account metadata, rollback on "
        "rejection and seven additional malformed input checks per suite.",
        "",
        "## Matched instructions",
        "",
        "Each cell shows the median CU and observed minimum–maximum for 64 seeded successful "
        "samples. Boundary cases and repeated executions do not increase the sample count. "
        "Lean and shared-source Rust figures come from the recorded paired run. This replay "
        "executes the Rattle ELF only.",
        "",
        "| Operation | Lean | Shared .rt via Rust | Rattle MIR via LLVM |",
        "|---|---:|---:|---:|",
    ]
    for op in range(1, 11):
        samples = [r for r in pairs if r[0] == str(op) and r[1].startswith("sample-")]
        cells = " | ".join(distribution(samples, i) for i in (3, 4, 5))
        lines.append(f"| {op}. {NAMES[op-1]} | {cells} |")

    lines += [
        "",
        "## Validator calculations",
        "",
        "The Rattle ELF also implements four validator calculations. These cells use the first "
        "64 successful records of each numbered batch. They measure isolated instructions "
        "inside the simulator. Neither paired ELF contains these operations.",
        "",
        "| Operation | Rattle MIR via LLVM |",
        "|---|---:|",
    ]
    for op in range(11, 15):
        samples = [r for r in rows if r[1].startswith(f"{op:02}-")][:64]
        lines.append(f"| {op}. {NAMES[op-1]} | {distribution(samples, 3)} |")

    lines += [
        "",
        "## Scope and artifacts",
        "",
        "These local LiteSVM costs include dispatch, ABI checks and serialization. The "
        "experimental MIR-to-LLVM backend dispatches 14 operations and adds runtime safety "
        "checks. Both paired images dispatch 10. The differences cannot be attributed to "
        "language choice alone. The replay does not measure complete protocol transactions, "
        "validator throughput or mainnet execution. Passing the fixtures does not prove compiler "
        "correctness.",
        "",
        "| Artifact | Bytes | SHA-256 |",
        "|---|---:|---|",
    ]
    for label, data in (("Rattle ELF", elf), ("`comparison.tsv`", comparison), ("`full.tsv`", full)):
        lines.append(f"| {label} | {len(data):,} | `{sha(data)}` |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path, metavar="PROGRAM.so")
    parser.add_argument("output", type=Path, metavar="OUTPUT_DIR")
    args = parser.parse_args()
    image = args.program.resolve(strict=True)
    elf = image.read_bytes()
    ensure(elf.startswith(b"\x7fELF\x02\x01"), "Expected a little-endian 64-bit ELF")
    base, first = baseline()
    second = portable(first)
    matched, _ = simulate(image, first)
    pairs, comparison = table_for(base, matched)
    rows, full = simulate(image, second)
    ensure(image.read_bytes() == elf, "The ELF changed during replay")

    # The first 64 successes per operation are shared by both suites.
    by_label = {label: (op, accepted, units) for op, label, accepted, units in rows}
    ensure(len(by_label) == len(rows), "Duplicate portable label")
    for op, label, accepted, units in matched:
        if label.startswith("sample-"):
            key = f"{int(op):02}-{int(label[7:]):04}"
            ensure(by_label[key] == (op, accepted, units), f"Different CU for repeated case {key}")

    text = report(elf, comparison, full, pairs, rows)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "comparison.tsv").write_bytes(comparison)
    (args.output / "full.tsv").write_bytes(full)
    (args.output / "REPORT.md").write_bytes(text.encode("utf-8"))
    print(f"Passed {len(pairs):,} paired and {len(rows):,} portable rows. See {args.output / 'REPORT.md'}")


if __name__ == "__main__":
    main()
