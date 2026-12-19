#!/bin/sh
# Compile the Rust-compatible shared source with the existing v1.57 sysroot.
# This path invokes rustc directly. No Rattle code generator is involved.
set -eu
cd "$(dirname "$0")"
: "${PLATFORM_TOOLS:=$HOME/.cache/solana/v1.57/platform-tools}"
export KERNELS_RT="$(cd .. && pwd)/kernels.rt"
mkdir -p build
nice -n 19 "$PLATFORM_TOOLS/rust/bin/rustc" --target sbpfv3-solana-solana \
    -C opt-level=3 -C panic=abort -C codegen-units=1 \
    --crate-type cdylib --edition 2021 -C lto=fat -C link-arg=--entry=entrypoint \
    -C link-arg=--strip-all -C link-arg=--no-undefined adapter.rs -o build/shared-rust.so
