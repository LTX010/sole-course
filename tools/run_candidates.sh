#!/bin/bash
# Re-test the old alignment/split candidates with the multi-pair design.
set -uo pipefail
cd /home/lx/Projects/bolt-course
PY=/home/lx/.local/bin/uv
RUN="taskset -c 0 $PY run --locked python /tmp/candidate_pairs.py"
for v in budget alignoff align32 cdsplit; do
  echo "===== $v ====="
  env VARIANT="$v" \
      PROG=build/bin/llvm-objdump.reloc \
      DATA_FILE=/tmp/wl2/merged.fdata \
      OUT_DIR="/tmp/cand-$v" \
      WORKLOAD_ARGS=-d:build/bin/llvm-objdump.reloc \
      BLOCKS=6 NULLS=2 \
      $RUN 2>&1 | grep -e "variant=" -e "A=" -e "B=" -e "measure" -e "changed"
done
echo "===== done ====="
