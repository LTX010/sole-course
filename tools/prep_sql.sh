#!/bin/bash
# Instrument SQLite, collect a profile for its own benchmark workload, and check
# that ICP has something to do there.
set -uo pipefail
cd /home/lx/Projects/bolt-course
OUT=/tmp/sql
rm -rf "$OUT"; mkdir -p "$OUT"
BOLT=bin/upstream/llvm-bolt
PROG=builds/sqlite/sqlite.orig

$BOLT "$PROG" --instrument \
  -runtime-instrumentation-lib=build/lib/libbolt_rt_instr.a \
  -instrumentation-file="$OUT/prof.fdata" \
  -instrumentation-file-append-pid=true \
  -instrumentation-binpath="$OUT/inst" \
  -o "$OUT/inst" > "$OUT/instrument.log" 2>&1
echo "instrument exit=$? size=$(stat -c%s "$OUT/inst" 2>/dev/null)"

for _ in $(seq 5); do
  "$OUT/inst" 800001 120000 100 > /dev/null
done
build/bin/merge-fdata "$OUT"/prof.fdata.* > "$OUT/merged.fdata" 2>/dev/null
echo "merged bytes=$(stat -c%s "$OUT/merged.fdata")"

worktrees/alignment-budget/build/bin/llvm-bolt "$PROG" -data "$OUT/merged.fdata" \
  -o "$OUT/probe.all" -reorder-blocks=ext-tsp -reorder-functions=cdsort \
  -split-functions -split-all-cold -split-eh -align-blocks -block-alignment=16 \
  -dyno-stats -indirect-call-promotion=all > "$OUT/probe.log" 2>&1
echo "probe exit=$? size=$(stat -c%s "$OUT/probe.all" 2>/dev/null)"
grep -e "ICP Total" -e "can be optimized" -e "callsites that are optimized" "$OUT/probe.log" | head -4
grep -e executed "$OUT/probe.log" | tail -1
grep -e "has non-empty" "$OUT/probe.log"
