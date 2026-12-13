#!/bin/bash
# Build Zstd variants that differ only in the block-alignment boundary,
# so the headroom of the alignment family can be measured before any policy work.
set -euo pipefail
cd /home/lx/Projects/bolt-course

ORIG=workloads/day2-zstd/prep.6RMOf5/zstd.orig
FDATA=results/day2/zstd/probe.niz5has7/train.fdata
BOLT=bin/upstream/llvm-bolt
OUT=/tmp/alnsweep
mkdir -p "$OUT"

COMMON="-reorder-blocks=ext-tsp -reorder-functions=cdsort -split-functions -split-all-cold -split-eh -dyno-stats"

for ALIGN in 0 16 32 64; do
  if [ "$ALIGN" = "0" ]; then
    FLAGS="-align-blocks=false"
  else
    FLAGS="-align-blocks -block-alignment=$ALIGN -align-blocks-threshold=3200 -align-blocks-min-size=16"
  fi
  # shellcheck disable=SC2086
  $BOLT "$ORIG" -data "$FDATA" -o "$OUT/zstd.align$ALIGN" $COMMON $FLAGS >"$OUT/rewrite-$ALIGN.log" 2>&1
  printf 'align=%-3s size=%s sha=%s\n' "$ALIGN" "$(stat -c%s "$OUT/zstd.align$ALIGN")" "$(sha256sum "$OUT/zstd.align$ALIGN" | cut -c1-16)"
done

echo "--- dyno deltas (executed instructions / taken branches) ---"
for ALIGN in 0 16 32 64; do
  printf 'align=%-3s ' "$ALIGN"
  grep -E 'executed instructions|taken branches' "$OUT/rewrite-$ALIGN.log" | tail -2 | tr '\n' ' '
  echo
done
