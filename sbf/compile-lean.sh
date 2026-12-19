#!/bin/sh
# Compile the original arithmetic definitions from pinned Git objects.
# No dependencies are fetched. The launch project's Lean dependencies
# and lean-svm executable must already have been built.
set -eu
cd "$(dirname "$0")"
: "${LEAN_LAUNCH:?Point LEAN_LAUNCH at the public lean-launch checkout}"
: "${LEAN_AMM:?Point LEAN_AMM at the public lean-amm checkout with the v2 source revision}"
: "${LEAN_PACKAGES:=$LEAN_LAUNCH/.lake/packages}"
launch=6336c53035839d27d588bab7361b10e0d1a5a0bf
amm=48b749137ba0381ee447b7d82057b6dbaf649bba
kit="$LEAN_PACKAGES/lean-solana-kit"
svm="$LEAN_PACKAGES/lean-svm"
test "$(git -C "$kit" rev-parse HEAD)" = 490190a5da8e195a93a172203863c15a6e5abf7f
test "$(git -C "$svm" rev-parse HEAD)" = 0b534f9df7dbb53c39579a1c89f827b26ae20e42
export LEAN_NUM_THREADS=4
export ELAN_TOOLCHAIN=leanprover/lean4:v4.36.0
LEAN_SYSROOT=$(lean --print-prefix)
export LEAN_SYSROOT
root="$PWD/build/lean"
mkdir -p "$root/LeanLaunch" "$root/LeanAmmV2"
export LEAN_PATH="$root:$kit/.lake/build/lib/lean:$svm/.lake/build/lib/lean:$LEAN_SYSROOT/lib/lean"
compile() {
  nice -n 19 "$LEAN_SYSROOT/bin/lean" -R "$root" -o "$root/$1.olean" "$root/$1.lean"
}
for f in Keys Calls Program Capped CreatorCap PumpMath; do
  git -C "$LEAN_LAUNCH" show "$launch:LeanLaunch/$f.lean" > "$root/LeanLaunch/$f.lean"
  compile "LeanLaunch/$f"
done
for f in Wide Fees Calls Program; do
  git -C "$LEAN_AMM" show "$amm:LeanAmmV2/$f.lean" > "$root/LeanAmmV2/$f.lean"
  compile "LeanAmmV2/$f"
done
cp Pair.lean "$root/Pair.lean"
compile Pair
nice -n 19 "$svm/.lake/build/bin/lean-svm" build Pair Pair.entrypoint -o build/lean.so
