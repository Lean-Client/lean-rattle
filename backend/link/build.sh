#!/usr/bin/env bash
# Compile LLVM IR directly with Solana's LLVM backend. No C or Rust frontend.
set -euo pipefail
if [[ $# != 2 ]]; then
  echo "usage: $0 input.ll output.so" >&2
  exit 2
fi
here="$(cd "$(dirname "$0")" && pwd)"
: "${PLATFORM_TOOLS:=$HOME/.cache/solana/v1.57/platform-tools}"
bin="$PLATFORM_TOOLS/llvm/bin"
runtime=("$PLATFORM_TOOLS"/rust/lib/rustlib/sbpfv3-solana-solana/lib/libcompiler_builtins-*.rlib)
if [[ ${#runtime[@]} != 1 || ! -r "${runtime[0]}" ]]; then
  echo "Expected exactly one sbpfv3 compiler_builtins archive from platform-tools v1.57" >&2
  exit 1
fi
input="$(realpath -e -- "$1")"
dest="$(realpath -m -- "$2")"
if [[ "$input" == "$dest" ]]; then
  echo "Refusing to overwrite the input IR" >&2
  exit 1
fi
mkdir -p -- "$(dirname "$dest")"
work="$(mktemp -d "$(dirname "$dest")/.sbf-link.XXXXXXXX")"
trap 'rm -rf -- "$work"' EXIT
export TMPDIR="$work"
nice -n 19 "$bin/clang" -x ir -target sbf -mcpu=v3 \
  -Xclang -target-feature -Xclang +static-syscalls \
  -fno-builtin -fno-stack-protector -O3 -c "$input" -o "$work/program.o"
nice -n 19 "$bin/ld.lld" -shared -Bsymbolic --gc-sections --no-undefined \
  --threads=1 -z notext -T "$here/sbf-v3.ld" --strip-all \
  "$work/program.o" "${runtime[0]}" -o "$work/program.so"
nice -n 19 python3 -B "$here/check.py" "$work/program.so"
mv -- "$work/program.so" "$dest"
