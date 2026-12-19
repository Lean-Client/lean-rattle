#!/usr/bin/env bash
# A full, serial offline replay. Only build/ and sbf/build/ receive artifacts.
set -euo pipefail
cd "$(dirname "$0")/.."
export LEAN_NUM_THREADS=4 CARGO_BUILD_JOBS=1
out=build/sbf-tests
mkdir -p "$out"
./rattle-sbf doctor
python3 -B -m unittest backend.test_abi backend.test_envelope backend.test_lower
node --test backend/test-client.mjs
backend/link/smoke.sh
python3 -B vectors/test_oracle.py
python3 -B vectors/generate.py
for demo in arithmetic bits; do
  python3 -B "backend/examples/$demo.py" | ./rattle-sbf test "backend/examples/$demo.rt" - \
    -o "$out/$demo.so" > "$out/$demo.tsv"
done
for demo in counter array quote; do
  extra=()
  if [[ $demo == counter ]]; then extra=(--stateful); fi
  if [[ $demo == quote ]]; then extra=(--module kernels.rt); fi
  ./rattle-sbf test "backend/examples/$demo.rt" "backend/examples/$demo.txt" \
    "${extra[@]}" -o "$out/$demo.so" > "$out/$demo.tsv"
done
./rattle-sbf test backend/examples/quota.rt backend/examples/quota.txt --accounts 2 \
  -o "$out/quota.so" > "$out/quota.tsv"
./rattle-sbf test backend/tests/split.rt backend/tests/split.txt --accounts 2 \
  -o "$out/split.so" > "$out/split.tsv"
cmp backend/results/quota.tsv "$out/quota.tsv"
cmp backend/results/quota.json "$out/quota.json"
./rattle-sbf build kernels.rt --emit-ir -o "$out/kernels.so"
./rattle-sbf inspect "$out/kernels.so"
python3 -B backend/replay.py "$out/kernels.so" "$out/evidence"
cmp backend/results/kernels.json "$out/kernels.json"
cmp backend/results/REPORT.md "$out/evidence/REPORT.md"
cmp backend/results/comparison.tsv "$out/evidence/comparison.tsv"
python3 -B backend/chart.py --check
echo "All fixtures, compute units and published hashes match."
