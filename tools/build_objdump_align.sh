#!/bin/bash
# Build llvm-objdump variants that differ only in the block-alignment boundary,
# so the ceiling of the alignment family on this workload can be measured.
set -uo pipefail
cd /home/lx/Projects/bolt-course
BOLT=bin/upstream/llvm-bolt
IN=build/bin/llvm-objdump.reloc
DATA=/tmp/objscreen/merged.fdata
OUT=/tmp/objscreen
COMMON="-reorder-blocks=ext-tsp -reorder-functions=cdsort -split-functions -split-all-cold -split-eh -dyno-stats"

for ALIGN in none 16 32 64; do
  case "$ALIGN" in
    none) FLAGS="-align-blocks=false" ;;
    16)   FLAGS="-align-blocks -block-alignment=16" ;;
    32)   FLAGS="-align-blocks -block-alignment=32" ;;
    64)   FLAGS="-align-blocks -block-alignment=64" ;;
  esac
  # shellcheck disable=SC2086
  $BOLT "$IN" -data "$DATA" -o "$OUT/obj.align$ALIGN" $COMMON $FLAGS > "$OUT/rw-$ALIGN.log" 2>&1
  printf 'align=%-5s size=%s\n' "$ALIGN" "$(stat -c%s "$OUT/obj.align$ALIGN")"
done

echo "== NOP / footprint"
~/.local/bin/uv run --locked python /tmp/nop_footprint.py \
  "$OUT/obj.alignnone" "$OUT/obj.align16" "$OUT/obj.align32" "$OUT/obj.align64" 2>/dev/null |
  grep -E -e disassembled -e "obj.align"
