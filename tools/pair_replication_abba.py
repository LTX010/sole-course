"""Multi-pair replication with strict ABBA block ordering.

Each block runs the pair in a fixed alternating order, so a systematic
"second process is faster" effect (page cache, CPU state) cancels exactly
instead of relying on randomised balance. Order is recorded per block.

Environment: BOLT_ROOT, BOLT, LLVM_OBJCOPY, PROG, DATA_FILE, OUT_DIR,
WORKLOAD_ARGS (colon separated), BLOCKS, NULLS.
"""

import hashlib
import itertools
import json
import os
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(os.environ.get("BOLT_ROOT", "/home/lx/Projects/bolt-course")).resolve()
BOLT = Path(os.environ.get("BOLT", ROOT / "worktrees/alignment-budget/build/bin/llvm-bolt")).resolve()
OBJCOPY = Path(os.environ.get("LLVM_OBJCOPY", ROOT / "build/bin/llvm-objcopy")).resolve()
OBJ = Path(os.environ.get("PROG", "build/bin/llvm-objdump.reloc"))
if not OBJ.is_absolute():
    OBJ = ROOT / OBJ
DATA = Path(os.environ["DATA_FILE"]).resolve()
OUT = Path(os.environ["OUT_DIR"]).resolve()
ARGV = os.environ.get("WORKLOAD_ARGS", "-d:build/bin/llc").split(":")
BLOCKS = int(os.environ.get("BLOCKS", "6"))
NULLS = int(os.environ.get("NULLS", "4"))
TIMEOUT = 900

FUNC_ORDER = ["hfsort", "hfsort+", "cdsort"]
BLOCK_ORDER = ["ext-tsp", "cache+", "cache", "normal"]
BASE = "-split-functions -split-all-cold -split-eh -align-blocks -block-alignment=16"


def build(tag: str, flags: list[str]) -> Path:
    dest = OUT / tag
    cmd = [str(BOLT), str(OBJ), "-data", str(DATA), "-o", str(dest), *BASE.split(), *flags]
    subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, timeout=3600)
    return dest


def section_hash(elf: Path, section: str = ".text") -> str:
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "section.bin"
        subprocess.run(
            [str(OBJCOPY), f"--dump-section={section}={output}", str(elf)],
            check=True,
            capture_output=True,
        )
        return hashlib.sha256(output.read_bytes()).hexdigest()[:12]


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


def output_hash(binary: Path) -> str:
    proc = subprocess.Popen([str(binary), *ARGV], cwd=ROOT, stdout=subprocess.PIPE)
    digest = hashlib.sha256()
    for chunk in iter(lambda: proc.stdout.read(1 << 20), b""):
        digest.update(chunk)
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"{binary.name} exited {proc.returncode} while hashing")
    return digest.hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    log = (OUT / "records.jsonl").open("w", encoding="utf-8")
    contexts = list(itertools.product(FUNC_ORDER, BLOCK_ORDER))
    print(f"workload={' '.join(ARGV)} contexts={len(contexts)} blocks={BLOCKS} nulls={NULLS}", flush=True)

    pairs = []
    for idx, (fo, bo) in enumerate(contexts):
        tag = f"c{idx:02d}-{fo}-{bo}"
        common = [f"-reorder-functions={fo}", f"-reorder-blocks={bo}"]
        none = build(f"{tag}-none", common + ["-indirect-call-promotion=none"])
        allb = build(f"{tag}-all", common + ["-indirect-call-promotion=all"])
        print(f"[build] {tag} text_none={section_hash(none)} text_all={section_hash(allb)}", flush=True)
        pairs.append((tag, "icp", none, allb))

    for idx, (fo, bo) in enumerate(contexts[:NULLS]):
        tag = f"n{idx:02d}-{fo}-{bo}"
        common = [f"-reorder-functions={fo}", f"-reorder-blocks={bo}"]
        a = build(f"{tag}-a", common + ["-indirect-call-promotion=none"])
        b = build(f"{tag}-b", common + ["-indirect-call-promotion=none"])
        print(f"[build] {tag} text_a={section_hash(a)} text_b={section_hash(b)}", flush=True)
        pairs.append((tag, "null", a, b))

    h_none = output_hash(pairs[0][2])
    h_all = output_hash(pairs[0][3])
    print(f"[verify] none={h_none[:16]} all={h_all[:16]} match={h_none == h_all}", flush=True)
    if h_none != h_all:
        raise RuntimeError("promoted binary changed program output")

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

