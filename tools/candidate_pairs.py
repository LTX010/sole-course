"""Multi-pair re-test of an existing BOLT candidate with a null control.

VARIANT selects which two flag sets are compared inside each layout context:

  budget   -align-blocks-budget=0        vs -align-blocks-budget=32
  budget64 -align-blocks-budget=0        vs -align-blocks-budget=64
  alignoff -align-blocks                 vs -align-blocks=false
  align32  -block-alignment=16           vs -block-alignment=32
  cdsplit  -split-strategy=profile2      vs -split-strategy=cdsplit

Every context also gets NUMPAIRS null pairs (the same flags twice), because two
artifacts with identical machine code can still differ by about 1%.

Environment: VARIANT, PROG, DATA_FILE, OUT_DIR, WORKLOAD_ARGS (colon separated),
BLOCKS, NULLS, CONTEXT_IDX (comma separated indices into 3x4 context grid).
"""

import hashlib
import itertools
import json
import os
import statistics
import subprocess
import time
from pathlib import Path

ROOT = Path("/home/lx/Projects/bolt-course")
BOLT = ROOT / "worktrees/alignment-budget/build/bin/llvm-bolt"
OBJ = Path(os.environ.get("PROG", "build/bin/llvm-objdump.reloc"))
if not OBJ.is_absolute():
    OBJ = ROOT / OBJ
DATA = Path(os.environ["DATA_FILE"])
OUT = Path(os.environ["OUT_DIR"])
ARGV = os.environ.get("WORKLOAD_ARGS", "-d:build/bin/llvm-objdump.reloc").split(":")
BLOCKS = int(os.environ.get("BLOCKS", "6"))
NULLS = int(os.environ.get("NULLS", "2"))
VARIANT = os.environ.get("VARIANT", "budget")
TIMEOUT = 900

COMMON = "-split-functions -split-all-cold -split-eh"
ALIGN_BUMP = "-align-blocks -block-alignment=16 -align-blocks-threshold=800 -align-blocks-min-size=0"

VARIANTS = {
    "budget": (ALIGN_BUMP + " -align-blocks-budget=0", ALIGN_BUMP + " -align-blocks-budget=32"),
    "budget64": (ALIGN_BUMP + " -align-blocks-budget=0", ALIGN_BUMP + " -align-blocks-budget=64"),
    "alignoff": ("-align-blocks -block-alignment=16", "-align-blocks=false"),
    "align32": ("-align-blocks -block-alignment=16", "-align-blocks -block-alignment=32"),
    "cdsplit": ("-split-strategy=profile2", "-split-strategy=cdsplit"),
}

FUNC_ORDER = ["hfsort", "hfsort+", "cdsort"]
BLOCK_ORDER = ["ext-tsp", "cache+", "cache", "normal"]
DEFAULT_IDX = "0,1,3,4,5,7,8,10"


def build(tag: str, flags: str) -> Path:
    dest = OUT / tag
    cmd = [str(BOLT), str(OBJ), "-data", str(DATA), "-o", str(dest), *COMMON.split(), *flags.split()]
    subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, timeout=3600)
    return dest


def section_hash(elf: Path, section: str = ".text") -> str:
    tmp = Path("/tmp/_sec5.bin")
    subprocess.run(
        [str(ROOT / "build/bin/llvm-objcopy"), f"--dump-section={section}={tmp}", str(elf)],
        check=True,
        capture_output=True,
    )
    return hashlib.sha256(tmp.read_bytes()).hexdigest()[:12]


def run(binary: Path) -> int:
    start = time.perf_counter_ns()
    proc = subprocess.run(
        [str(binary), *ARGV],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=TIMEOUT,
    )
    elapsed = time.perf_counter_ns() - start
    if proc.returncode != 0:
        raise RuntimeError(f"{binary.name} exited {proc.returncode}")
    return elapsed


def main() -> None:
    a_flags, b_flags = VARIANTS[VARIANT]
    OUT.mkdir(parents=True, exist_ok=True)
    log = (OUT / "records.jsonl").open("w", encoding="utf-8")
    grid = list(itertools.product(FUNC_ORDER, BLOCK_ORDER))
    idx = [int(x) for x in os.environ.get("CONTEXT_IDX", DEFAULT_IDX).split(",")]
    contexts = [grid[i] for i in idx]
    print(f"variant={VARIANT} contexts={len(contexts)} blocks={BLOCKS} nulls={NULLS}", flush=True)
    print(f"A={a_flags}\nB={b_flags}", flush=True)

    pairs = []
    for k, (fo, bo) in enumerate(contexts):
        tag = f"c{k:02d}-{fo}-{bo}"
        ctx = [f"-reorder-functions={fo}", f"-reorder-blocks={bo}"]
        a = build(f"{tag}-a", " ".join(ctx + [a_flags]))
        b = build(f"{tag}-b", " ".join(ctx + [b_flags]))
        ha, hb = section_hash(a), section_hash(b)
        print(f"[build] {tag} text_a={ha} text_b={hb} changed={ha != hb}", flush=True)
        pairs.append((tag, "icp", a, b))

    for k, (fo, bo) in enumerate(contexts[:NULLS]):
        tag = f"n{k:02d}-{fo}-{bo}"
        ctx = [f"-reorder-functions={fo}", f"-reorder-blocks={bo}"]
        a = build(f"{tag}-a", " ".join(ctx + [a_flags]))
        b = build(f"{tag}-b", " ".join(ctx + [a_flags]))
        print(f"[build] {tag} text_a={section_hash(a)} text_b={section_hash(b)}", flush=True)
        pairs.append((tag, "null", a, b))

    for tag, kind, a, b in pairs:
        run(a)
        run(b)
        ratios = []
        for block in range(BLOCKS):
            seq = [a, b] if block % 2 == 0 else [b, a]
            times = {binary.name: run(binary) for binary in seq}
            ratios.append(times[b.name] / times[a.name])
            log.write(
                json.dumps(
                    {
                        "variant": VARIANT,
                        "context": tag,
                        "kind": kind,
                        "block": block,
                        "order": [binary.name for binary in seq],
                        "a_ns": times[a.name],
                        "b_ns": times[b.name],
                        "ratio": ratios[-1],
                    }
                )
                + "\n"
            )
            log.flush()
        print(
            f"[measure] {tag} {kind} median={statistics.median(ratios):.4f} "
            f"mean={statistics.fmean(ratios):.4f} min={min(ratios):.4f} max={max(ratios):.4f}",
            flush=True,
        )
    log.close()


if __name__ == "__main__":
    main()
