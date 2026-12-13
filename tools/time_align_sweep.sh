#!/bin/bash
# Paired timing of the block-alignment boundary variants on the Zstd workload.
set -uo pipefail
cd /home/lx/Projects/bolt-course
I=workloads/day2-zstd/prep.6RMOf5/inputs/holdout1.tar
ARGS=()
for _ in $(seq 20); do ARGS+=("$I"); done
taskset -c 0 ~/.local/bin/uv run --locked python /tmp/ab_headroom.py \
  A=workloads/day2-zstd/prep.6RMOf5/zstd.orig \
  B16=/tmp/alnsweep/zstd.align16 \
  B32=/tmp/alnsweep/zstd.align32 \
  B64=/tmp/alnsweep/zstd.align64 \
  -q -9 -c "${ARGS[@]}"
