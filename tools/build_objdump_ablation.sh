#!/bin/bash
# Ablation of the llvm-objdump pipeline: where does the BOLT gain come from,
# and do the remaining knobs (tail duplication, split strategy) still have room?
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
  $BOLT "$IN" -data "$DATA" -o "$OUT/v-$name" $BASE "$@" > "$OUT/rw-$name.log" 2>&1
  local rc=$?
  printf '%-12s exit=%s size=%s\n' "$name" "$rc" "$(stat -c%s "$OUT/v-$name" 2>/dev/null)"
  grep -E -e "splitting separates" -e "reordering modified" "$OUT/rw-$name.log" | tr '\n' ' '
  echo
}

build full
build nosplit      -split-functions=false
build noreorder    -reorder-functions=none
build noexttsp     -reorder-blocks=none
build tailaggr     -tail-duplication=aggressive
build cdsplit      -split-strategy=cdsplit
