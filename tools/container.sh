#!/usr/bin/env bash
# Source this only from the repository root. No credentials or home directory
# enter the container. Supply a locally installed container image.
set -euo pipefail
image=${BENCH_IMAGE:-debian:bookworm-slim}
box=(docker run --pull never --rm --init --network none --cap-drop=ALL
  --security-opt=no-new-privileges --read-only --pids-limit=80
  --ulimit core=0 --ulimit stack=134217728 --user "$(id -u):$(id -g)"
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=192m -e HOME=/tmp -e LC_ALL=C)
