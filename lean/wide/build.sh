#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build/lean-wide-src
export LEAN_NUM_THREADS=4
toolchain=leanprover/lean4:v4.36.0
# Preserve the Lean body as a specification. Change only its native binding.
test "$(grep -c '^def mulDiv ' lean/Main.lean)" -eq 1
sed '/^def mulDiv /i @[extern "study_wide_mul_div"]' lean/Main.lean > build/lean-wide-src/Main.lean
nice -n 19 elan run "$toolchain" lean -R build/lean-wide-src -c build/lean-wide.c build/lean-wide-src/Main.lean
grep -q '= study_wide_mul_div(' build/lean-wide.c
nice -n 19 elan run "$toolchain" leanc -O3 -o build/lean-wide build/lean-wide.c lean/wide/mul_div.c
