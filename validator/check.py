"""Run the pinned validator definitions on selected study inputs, offline."""
import os
from collections import Counter
from pathlib import Path
import re
from struct import Struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PIN = "ab94d3d292f113bc00faf8f703fc95fe049c5c72"
LEAN = ["elan", "run", "leanprover/lean4:v4.36.0", "lean", "-j2"]
VECTORS = HERE.parent / "build" / "vectors"
HEADER = Struct("<QQ")
ROW = Struct("<10Q")
ANSWER = Struct("<6Q")


def compile_client(repo, root):
    """Compile the import closure of Solana.Leader from immutable blobs."""
    done = set()

    def visit(module):
        if module in done:
            return
        rel = module.replace(".", "/") + ".lean"
        source = ("rt/" if module == "Rt" else "lib/") + rel
        data = subprocess.check_output(["git", "-C", repo, "show", PIN + ":" + source])
        for dep in re.findall(r"^import ([A-Za-z0-9_.]+)$", data.decode(), re.M):
            visit(dep)
        path = root / rel
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
        build = subprocess.run([*LEAN, "-o", path.with_suffix(".olean"), rel], cwd=root,
                               stdout=subprocess.PIPE)
        if build.returncode:
            sys.stderr.buffer.write(build.stdout)
            build.check_returncode()
        done.add(module)

    visit("Solana.Leader")
    print(f"Built {len(done)} upstream modules at {PIN}", flush=True)


def representable(r):
    """Choose rows by input shape alone, before reading expected answers."""
    u32 = 2**32 - 1
    if r[0] == 11:
        return max(r[2], r[4]) <= 10_485_760 and r[5] <= u32 and r[6] in (1, 2)
    if r[0] == 12:
        return r[1] <= 1 and max(r[2:5]) <= u32 and 1 <= r[6] <= 12
    if r[0] == 13:
        return (1 <= r[1] <= 12 and max(r[2:5]) <= 255 and 1 <= r[5] <= 61
                and sum(bool(x) for x in r[2:5]) <= r[6] <= 4096
                and r[7] <= 1_400_000 and r[8] <= 2**26)
    if r[0] == 14:
        return max(r[1:3]) <= 50_000_000 and r[3] <= 20_000_000 and max(r[4:6]) <= u32
    return False


def compare(root):
    selected = []
    for batch in ("11", "12", "13", "14", "edge"):
        raw = (VECTORS / (batch + ".bin")).read_bytes()
        answers = (VECTORS / (batch + ".out")).read_bytes()
        n = 4096 if batch == "edge" else 1024
        if (HEADER.unpack_from(raw) != (1, n) or len(raw) != HEADER.size + n * ROW.size
                or len(answers) != n * ANSWER.size):
            sys.exit("Invalid batch " + batch)
        for i, r in enumerate(ROW.iter_unpack(raw[HEADER.size:])):
            if representable(r):
                selected.append((batch, i, r, ANSWER.unpack_from(answers, i * ANSWER.size)))

    inputs = b"".join(ROW.pack(*r) for _, _, r, _ in selected)
    result = subprocess.run([*LEAN, "--run", HERE / "Probe.lean"], cwd=root,
                            input=inputs, stdout=subprocess.PIPE, check=True)
    if len(result.stdout) != ANSWER.size * len(selected):
        sys.exit("Unexpected upstream result length")
    counts = Counter()
    for (batch, i, r, expected), actual in zip(selected, ANSWER.iter_unpack(result.stdout)):
        if actual != expected:
            sys.exit(f"{batch} row {i} {r}: upstream {actual} disagrees with study {expected}")
        counts[r[0], batch == "edge"] += 1
    for op in range(11, 15):
        if counts[op, False] != 1024 or not counts[op, True]:
            sys.exit(f"Missing coverage for op {op}")
        print(f"{op}: {counts[op, False]} timed + {counts[op, True]} edge rows matched")
    print(f"All {len(selected)} selected rows matched the pinned upstream definitions.")


def main(repo):
    with tempfile.TemporaryDirectory(prefix="source-", dir=HERE) as directory:
        root = Path(directory)
        os.environ.update(LEAN_PATH=str(root), LEAN_NUM_THREADS="2")
        compile_client(repo, root)
        compare(root)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 validator/check.py /path/to/lean-Solana-client")
    main(Path(sys.argv[1]).resolve())
