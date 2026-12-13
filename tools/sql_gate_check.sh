#!/bin/bash
# Does the auto gate leave SQLite byte-identical to =none?
set -uo pipefail
cd /home/lx/Projects/bolt-course
B=worktrees/alignment-budget/build/bin/llvm-bolt
OC=build/bin/llvm-objcopy
OUT=/tmp/sqlgate
rm -rf "$OUT"; mkdir -p "$OUT"
COMMON="-reorder-blocks=ext-tsp -reorder-functions=cdsort -split-functions -split-all-cold -split-eh -align-blocks -block-alignment=16"
for m in none auto all; do
  # shellcheck disable=SC2086
  $B builds/sqlite/sqlite.orig -data /tmp/sql/merged.fdata -o "$OUT/sql.$m" \
    $COMMON -indirect-call-promotion=$m > "$OUT/$m.log" 2>&1
  $OC --dump-section=.text="$OUT/$m.text" "$OUT/sql.$m" 2>/dev/null
  printf '%-5s size=%s text=%s\n' "$m" "$(stat -c%s "$OUT/sql.$m")" "$(sha256sum "$OUT/$m.text" | cut -c1-12)"
done
grep -e "ICP auto" "$OUT/auto.log"
