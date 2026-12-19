#!/usr/bin/env bash
# Compile one source file with Rattle's own frontend. Only the binary MIR
# is returned on stdout. No host credentials or writable mounts are exposed.
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/container.sh
: "${RATTLE_ROOT:=$PWD/.local/rattle}"
: "${RATTLE_BIN:=$PWD/.local/compiler}"
: "${RATTLE_SHA256:=f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0}"
if [[ ! -x "$RATTLE_BIN" || ! -f "$RATTLE_ROOT/library/core/src/lib.rt" ]]; then
  echo "Set RATTLE_ROOT and RATTLE_BIN to the pinned source and compiler. See backend/README.md." >&2
  exit 2
fi
bin="$(realpath "$RATTLE_BIN")"
if [[ "$(sha256sum "$bin" | cut -d' ' -f1)" != "$RATTLE_SHA256" ]]; then
  echo "Rattle compiler hash mismatch, refusing to execute" >&2
  exit 2
fi
test -f "$1/lib.rt"
"${box[@]}" --cpus=2 --memory=8g --memory-swap=8g \
  -v "$bin:/tools/rattle:ro" -v "$(realpath "$RATTLE_ROOT/library"):/library:ro" \
  -v "$(realpath "$1"):/source:ro" -w /tmp "$image" /usr/bin/nice -n 19 /bin/sh -ec '
  /tools/rattle interface --threads 2 --library-crates core --crate-name core \
    --output /tmp/core.rti --codegen-output /tmp/core.rtc /library/core/src/lib.rt >&2
  /tools/rattle mir --threads 2 --library-crates core --crate-name program \
    --interface /tmp/core.rti --codegen-interface /tmp/core.rtc \
    --output /tmp/program.mir /source/lib.rt >&2
  cat /tmp/program.mir
'
