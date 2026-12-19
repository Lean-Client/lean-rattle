#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/container.sh
: "${RATTLE_ROOT:?Set RATTLE_ROOT to the rattle/ subdirectory of the Anthropic source tree}"
bin=$(realpath "${RATTLE_BIN:-$RATTLE_ROOT/build/rattle}")
test -f "$bin" && test -x "$bin"
if [[ -n ${RATTLE_SHA256:-} ]]; then
  [[ "$(sha256sum "$bin" | cut -d' ' -f1)" == "$RATTLE_SHA256" ]] || exit 1
fi
mkdir -p build
tmp=$(mktemp -d build/compile.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/input"
cp -- kernels.rt main.rt "$tmp/input/"
# The compiler gets no writable host mount. Its output is captured as data.
"${box[@]}" --cpus=2 --memory=12g --memory-swap=12g \
  -v "$bin:/tools/rattle:ro" -v "$(realpath "$RATTLE_ROOT/library"):/library:ro" \
  -v "$(realpath "$tmp/input"):/input:ro" -w /tmp "$image" /usr/bin/nice -n 19 /bin/sh -ec '
  /tools/rattle build --threads 2 --unproved --crate-name study --output /tmp/study -O3 \
    --library-crates core,os,access,heap,global,alloc,std \
    core=/library/core/src/lib.rt os=/library/os/src/lib.rt,core \
    access=/library/access/src/lib.rt,core,os heap=/library/heap/src/lib.rt,core,os \
    global=/library/global/src/lib.rt,core alloc=/library/alloc/src/lib.rt,core,global \
    std=/library/std/src/lib.rt,core,os,access,heap,global,alloc \
    study=/input/main.rt,core,std >&2
  cat /tmp/study
' > "$tmp/rattle-native"
test "$(head -c4 "$tmp/rattle-native")" = $'\x7fELF'
chmod 0555 "$tmp/rattle-native"
mv -f "$tmp/rattle-native" build/rattle-native
sha256sum "$bin" |cut -d' ' -f1 > build/compiler.sha256
