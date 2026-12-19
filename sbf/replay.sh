#!/bin/sh
# Offline replay. All generated files go in this checkout's ignored sbf/build.
set -eu
cd "$(dirname "$0")"
export CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true LEAN_NUM_THREADS=4
./compile-lean.sh
./compile-rust.sh
nice -n 19 cargo build --manifest-path runner/Cargo.toml --target-dir build/host \
  --release --offline --locked -j 1
nice -n 19 python3 -B cases.py > build/cases.txt
nice -n 19 build/host/release/sbf-pairs build/lean.so build/shared-rust.so \
  < build/cases.txt > build/results.tsv
nice -n 19 python3 -B summarize.py > build/RESULTS.md
cat build/RESULTS.md
diff -u RESULTS.md build/RESULTS.md
