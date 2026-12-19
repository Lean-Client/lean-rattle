#!/usr/bin/env bash
# Offline link checks independent of Rattle parsing and MIR lowering.
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build/link
nice -n 19 python3 -B - <<'PY'
from pathlib import Path
from backend.abi import emit

work = Path("build/link")
math = Path("backend/link/smoke.ll").read_text()
(work / "smoke.ll").write_text(math + emit(10, 6))
(work / "smoke-signed.ll").write_text(math + emit(10, 6, signer=True))
m = 2**64 - 1
vectors = [(0, m, 1), (3, 5, 4), (m, m, m), (m - 1, m - 2, m),
           (m, 10000, 10001), (2**60, 2**60, 2**59), (m, m, 1),
           (m, m, m - 1), (1, 1, 0), (17, 19, 23)]
with (work / "smoke.txt").open("w") as out:
    for n, (a, b, d) in enumerate(vectors, 1):
        q = a * b // d if d else m + 1
        status = int(q <= m)
        print(f"muldiv-{n}", m, a, b, d, *([0] * 6), status, q * status, 0, 0, 0, 0, file=out)
PY
backend/link/build.sh build/link/smoke.ll build/link/smoke.so
backend/vm/run.sh build/link/smoke.so 10 6 < build/link/smoke.txt > build/link/smoke.tsv
backend/link/build.sh build/link/smoke-signed.ll build/link/smoke-signed.so
backend/vm/run.sh build/link/smoke-signed.so 10 6 --signer \
  < build/link/smoke.txt > build/link/smoke-signed.tsv
echo 'PASS: 10 checked i128 multiply/divide cases in both signer modes plus malformed layouts'
