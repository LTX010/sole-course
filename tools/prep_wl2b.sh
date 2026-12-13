#!/bin/bash
# Rebuild the instrumentation artifacts lost to the reboot, then collect the
# profile for the second workload (objdump -d build/bin/llc).
set -uo pipefail
cd /home/lx/Projects/bolt-course
OUT=/tmp/wl2
rm -rf "$OUT"; mkdir -p "$OUT"
BOLT=bin/upstream/llvm-bolt
IN=build/bin/llvm-objdump.reloc

$BOLT "$IN" --instrument \
  -runtime-instrumentation-lib=build/lib/libbolt_rt_instr.a \
  -instrumentation-file="$OUT/prof.fdata" \
  -instrumentation-file-append-pid=true \
  -instrumentation-binpath="$OUT/obj.inst" \
  -o "$OUT/obj.inst" > "$OUT/instrument.log" 2>&1
echo "instrument exit=$? size=$(stat -c%s "$OUT/obj.inst" 2>/dev/null)"

for _ in $(seq 5); do
  "$OUT/obj.inst" -d build/bin/llc > /dev/null
done
build/bin/merge-fdata "$OUT"/prof.fdata.* > "$OUT/merged.fdata" 2>/dev/null
echo "merged bytes=$(stat -c%s "$OUT/merged.fdata")"

# quick sanity build: how much does ICP remove on this workload?
worktrees/alignment-budget/build/bin/llvm-bolt "$IN" -data "$OUT/merged.fdata" \
  -o "$OUT/probe.all" -reorder-blocks=ext-tsp -reorder-functions=cdsort \
  -split-functions -split-all-cold -split-eh -align-blocks -block-alignment=16 \
  -dyno-stats -indirect-call-promotion=all > "$OUT/probe.log" 2>&1
echo "probe exit=$?"
grep -e "ICP Total" -e "ICP percentage of indirect calls" -e "indirect calls" "$OUT/probe.log" | head -4
