#!/bin/bash
# Offline, deterministic acceptance check for -indirect-call-promotion=auto.
#
#   bash check.sh structure   # option surface only (seconds, no BOLT runs)
#   bash check.sh quick       # + zstd (low density) must be byte-identical
#   bash check.sh full        # + objdump (high density) must equal =all
#
# Works in two layouts:
#   container : bin/ and workloads/ next to this script (Dockerfile COPY payload/ ./)
#   host      : this script next to a payload/ directory made by stage-context.sh
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=${1:-quick}
ROOT=$HERE
if [ -d "$HERE/payload" ]; then
  ROOT=$HERE/payload
fi
cd "$ROOT"
BOLT=./bin/llvm-bolt
OC=./bin/llvm-objcopy
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
FAIL=0

ok()  { printf 'PASS %s\n' "$*"; }
bad() { printf 'FAIL %s\n' "$*"; FAIL=1; }

text_hash() {
  "$OC" --dump-section=.text="$TMP/sec.bin" "$1" > /dev/null 2>&1
  sha256sum "$TMP/sec.bin" | cut -d' ' -f1
}

build() { # <program> <profile> <out> <mode> <log>
  "$BOLT" "$1" -data "$2" -o "$3" -align-blocks -block-alignment=16 \
    -indirect-call-promotion="$4" > "$5" 2>&1
}

echo "== artifacts"
( cd "$ROOT" && sha256sum -c "$HERE/artifacts.sha256" )

echo "== option surface"
HELP=$("$BOLT" --help-hidden 2>/dev/null || true)
case "$HELP" in
  *"enough indirect-call activity"*) ok "auto enum value present" ;;
  *) bad "auto enum value missing" ;;
esac
case "$HELP" in
  *"icp-auto-min-density"*) ok "icp-auto-min-density present" ;;
  *) bad "icp-auto-min-density missing" ;;
esac

if [ "$MODE" != "structure" ]; then
  echo "== low density: zstd (auto must equal none)"
  build workloads/zstd.orig workloads/zstd.fdata "$TMP/z.none" none "$TMP/z-none.log"
  build workloads/zstd.orig workloads/zstd.fdata "$TMP/z.auto" auto "$TMP/z-auto.log"
  build workloads/zstd.orig workloads/zstd.fdata "$TMP/z.all"  all  "$TMP/z-all.log"
  H_NONE=$(text_hash "$TMP/z.none"); H_AUTO=$(text_hash "$TMP/z.auto"); H_ALL=$(text_hash "$TMP/z.all")
  echo "  none=$H_NONE auto=$H_AUTO all=$H_ALL"
  grep -e "ICP auto" "$TMP/z-auto.log" | sed 's/^/  /' || true
  [ "$H_NONE" = "$H_AUTO" ] && ok "zstd auto == none (byte identical)" || bad "zstd auto != none"
  [ "$H_NONE" != "$H_ALL" ] && ok "zstd all differs (the gate is what skips)" || bad "zstd all == none (control broken)"
  grep -q "skipped" "$TMP/z-auto.log" && ok "zstd gate logged skipped" || bad "zstd gate did not log skipped"
fi

if [ "$MODE" = "full" ]; then
  echo "== high density: llvm-objdump (auto must equal all)"
  build workloads/objdump.reloc workloads/objdump.fdata "$TMP/o.none" none "$TMP/o-none.log"
  build workloads/objdump.reloc workloads/objdump.fdata "$TMP/o.auto" auto "$TMP/o-auto.log"
  build workloads/objdump.reloc workloads/objdump.fdata "$TMP/o.all"  all  "$TMP/o-all.log"
  H_NONE=$(text_hash "$TMP/o.none"); H_AUTO=$(text_hash "$TMP/o.auto"); H_ALL=$(text_hash "$TMP/o.all")
  echo "  none=$H_NONE auto=$H_AUTO all=$H_ALL"
  grep -e "ICP auto" "$TMP/o-auto.log" | sed 's/^/  /' || true
  [ "$H_AUTO" = "$H_ALL" ] && ok "objdump auto == all (byte identical)" || bad "objdump auto != all"
  [ "$H_NONE" != "$H_AUTO" ] && ok "objdump auto != none (gate fired)" || bad "objdump auto == none (gate did not fire)"
  grep -q "enabled" "$TMP/o-auto.log" && ok "objdump gate logged enabled" || bad "objdump gate did not log enabled"
fi

if [ "$FAIL" -eq 0 ]; then
  echo "== result: OK (mode=$MODE)"
else
  echo "== result: FAILED (mode=$MODE)"
fi
exit "$FAIL"
