#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/container.sh
mkdir -p build
cc -std=c11 -O2 -Wall -Wextra -Werror -static tools/runner.c -o build/runner
cpu=${BENCH_CPU:-$(python3 -c 'import os;print(max(os.sched_getaffinity(0)))')}
export BENCH_CPU="$cpu"
export BENCH_IMAGE_ID=$(docker image inspect "$image" --format '{{.Id}}')
extra=()
if [[ ${WITH_WIDE:-0} == 1 ]]; then
  test -x build/lean-wide
  extra=(-v "$PWD/build/lean-wide:/run/lean-wide:ro")
fi
test -x build/lean-native && test -x build/rattle-native || exit 1
python3 -B tools/bench.py "$@" -- "${box[@]}" --env LEAN_NUM_THREADS=1 --cpuset-cpus="$cpu" --memory=1g --memory-swap=1g \
  -v "$PWD/build/lean-native:/run/lean-native:ro" -v "$PWD/build/rattle-native:/run/rattle-native:ro" \
  "${extra[@]}" -v "$PWD/build/runner:/run/runner:ro" -i "$image" /usr/bin/nice -n 19 /run/runner
