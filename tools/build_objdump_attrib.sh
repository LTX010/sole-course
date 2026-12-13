#!/bin/bash
# Attribute the llvm-objdump gain: pure rewrite (no layout) plus off-by-default knobs.
set -uo pipefail
cd /home/lx/Projects/bolt-course
BOLT=bin/upstream/llvm-bolt
IN=build/bin/llvm-objdump.reloc
DATA=/tmp/objscreen/merged.fdata
OUT=/tmp/objscreen
BASE="-reorder-blocks=ext-tsp -reorder-functions=cdsort -split-functions -split-all-cold -split-eh -align-blocks -block-alignment=16 -dyno-stats"

build() {
  local name=$1; shift
  # shellcheck disable=SC2086
  $BOLT "$IN" -data "$DATA" -o "$OUT/$name" $BASE "$@" > "$OUT/rw-$name.log" 2>&1
  printf '%-10s exit=%s size=%s\n' "$name" "$?" "$(stat -c%s "$OUT/$name" 2>/dev/null)"
}

# pure rewrite: no layout decisions at all
build x-min -reorder-blocks=none -reorder-functions=none -split-functions=false -align-blocks=false
build x-icf -icf
build x-jtaggr -jt-footprint-reduction=aggressive
build x-icpall -indirect-call-promotion=all
build x-frameopt -frame-opt=all

echo "== shortening / PLT stats"
for n in x-min x-icf; do printf '%-8s ' $n; grep -E -e "instructions were shortened" -e "PLT" $OUT/rw-$n.log | head -3 | tr '\n' ' '; echo; done
grep -E -e "instructions were shortened" $OUT/rw-full.log | head -2
