#!/usr/bin/env bash
# Offline, serial LiteSVM tests. Keep paths relative to the caller.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_TARGET_DIR="$root/sbf/build/host"
nice -n 19 cargo build --quiet --offline --locked --release -j 1 \
    --manifest-path "$root/backend/vm/Cargo.toml"
exec nice -n 19 "$CARGO_TARGET_DIR/release/rattle-vm-check" "$@"
