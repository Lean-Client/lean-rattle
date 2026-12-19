#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
toolchain=leanprover/lean4:v4.36.0
elan run "$toolchain" lean -c build/lean-native.c lean/Main.lean
elan run "$toolchain" leanc -O3 -o build/lean-native build/lean-native.c
