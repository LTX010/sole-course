#!/bin/bash
# Stage the Docker build context from the local build tree and tar it.
# Run on the build machine, not inside the container.
set -euo pipefail
BC=${BC:-/home/lx/Projects/bolt-course}
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"

rm -rf payload
mkdir -p payload/bin payload/workloads payload/lib

cp "$BC/worktrees/alignment-budget/build/bin/llvm-bolt" payload/bin/llvm-bolt
if [ -x "$BC/worktrees/alignment-budget/build/bin/llvm-objcopy" ]; then
  cp "$BC/worktrees/alignment-budget/build/bin/llvm-objcopy" payload/bin/llvm-objcopy
else
  cp "$BC/build/bin/llvm-objcopy" payload/bin/llvm-objcopy
fi

cp "$BC/workloads/day2-zstd/prep.6RMOf5/zstd.orig" payload/workloads/zstd.orig
cp "$BC/results/day2/zstd/probe.niz5has7/train.fdata" payload/workloads/zstd.fdata
cp "$BC/build/bin/llvm-objdump.reloc" payload/workloads/objdump.reloc
cp "${OBJD_ON:?set OBJD_ON to the objdump profile}" payload/workloads/objdump.fdata

# The two payload programs must carry relocations for BOLT to rewrite them.
for f in payload/workloads/zstd.orig payload/workloads/objdump.reloc; do
  if ! "$BC/build/bin/llvm-readelf" -SW "$f" | grep -q '\.rela\.text'; then
    echo "ERROR: $f has no .rela.text" >&2
    exit 1
  fi
done

# Ship the non-glibc shared libraries so the image needs no package manager.
for lib in libz.so.1 libzstd.so.1 liblzma.so.5 libstdc++.so.6 libgcc_s.so.1; do
  src=$(ldd payload/bin/llvm-bolt | awk -v l="$lib" '$1 == l {print $3}')
  if [ -z "$src" ]; then
    echo "ERROR: ldd did not resolve $lib" >&2
    exit 1
  fi
  cp -L "$src" "payload/lib/$lib"
done
ls -la payload/lib

( cd payload && find . -type f | sort | xargs sha256sum ) > artifacts.sha256
( cd payload && find . -type f -printf '%s\t%p\n' | sort -k2 ) > payload-files.tsv
tar -czf docker-context.tar.gz Dockerfile check.sh payload artifacts.sha256 payload-files.tsv
sha256sum docker-context.tar.gz > docker-context.sha256
cat docker-context.sha256
