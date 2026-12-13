#!/bin/bash
# Screen llvm-objdump for BOLT headroom: instrument, profile, optimize.
# Workload: disassemble a ~23 MB ELF (~2.3 s per run), same input for profile and timing.
set -uo pipefail
cd /home/lx/Projects/bolt-course
BOLT=bin/upstream/llvm-bolt
MERGE=build/bin/merge-fdata
IN=build/bin/llvm-objdump.reloc
OBJ=build/bin/llvm-objdump.reloc
OUT=/tmp/objscreen
mkdir -p "$OUT"

echo "== instrument"
$BOLT "$IN" --instrument \
  -runtime-instrumentation-lib=build/lib/libbolt_rt_instr.a \
  -instrumentation-file="$OUT/prof.fdata" \
  -instrumentation-file-append-pid=true \
  -instrumentation-binpath="$OUT/obj.inst" \
  -o "$OUT/obj.inst" > "$OUT/instrument.log" 2>&1
echo "instrument exit=$? size=$(stat -c%s "$OUT/obj.inst" 2>/dev/null)"

echo "== collect profile (10 runs)"
for _ in $(seq 10); do "$OUT/obj.inst" -d "$OBJ" > /dev/null; done
"$MERGE" "$OUT"/prof.fdata.* > "$OUT/merged.fdata"
echo "merged bytes=$(stat -c%s "$OUT/merged.fdata")"

echo "== optimize"
$BOLT "$IN" -data "$OUT/merged.fdata" -o "$OUT/obj.bolt" \
  -reorder-blocks=ext-tsp -reorder-functions=cdsort \
  -split-functions -split-all-cold -split-eh -dyno-stats \
  > "$OUT/optimize.log" 2>&1
echo "optimize exit=$? size=$(stat -c%s "$OUT/obj.bolt" 2>/dev/null)"
grep -E -e "has non-empty execution profile" -e "splitting separates" -e "reordering modified" "$OUT/optimize.log"
grep -E -e "executed instructions" -e "taken branches" "$OUT/optimize.log" | tail -2
