"""Multi-pair replication: is the ICP gain real once build/layout luck is sampled?

For each layout context (a combination of function- and block-reordering
algorithms) build two binaries that differ only in -indirect-call-promotion, then
measure them pair-wise. A null group repeats the build twice with identical flags
so the "different artifact, same machine code" offset is measured the same way.

Use taskset to pin the experiment. Results are written to JSONL as they are
produced so a long run can be inspected mid-flight.

Environment: BOLT_ROOT, BOLT, LLVM_OBJCOPY, PROG, DATA_FILE, OUT_DIR,
WORKLOAD_ARGS (colon separated), BLOCKS.
"""

import itertools
import json
import os
import random
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(os.environ.get("BOLT_ROOT", "/home/lx/Projects/bolt-course")).resolve()
BOLT = Path(os.environ.get("BOLT", ROOT / "worktrees/alignment-budget/build/bin/llvm-bolt")).resolve()
OBJCOPY = Path(os.environ.get("LLVM_OBJCOPY", ROOT / "build/bin/llvm-objcopy")).resolve()
OBJ = ROOT / os.environ.get("PROG", "build/bin/llvm-objdump.reloc")
DATA = Path(os.environ.get("DATA_FILE", "/tmp/objscreen/merged.fdata")).resolve()
OUT = Path(os.environ.get("OUT_DIR", "/tmp/icpmulti")).resolve()
ARGV = os.environ.get("WORKLOAD_ARGS", "-d:build/bin/llvm-objdump.reloc").split(":")
BLOCKS = int(os.environ.get("BLOCKS", "8"))
TIMEOUT = 600

FUNC_ORDER = ["hfsort", "hfsort+", "cdsort"]
BLOCK_ORDER = ["ext-tsp", "cache+", "cache", "normal"]
BASE = "-split-functions -split-all-cold -split-eh -align-blocks -block-alignment=16"


def build(tag: str, flags: list[str]) -> Path:
    dest = OUT / tag
    cmd = [str(BOLT), str(OBJ), "-data", str(DATA), "-o", str(dest), *BASE.split(), *flags]
    subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, timeout=1800)
    return dest


def section_hash(elf: Path, section: str) -> str:
    import hashlib

    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "section.bin"
        subprocess.run(
            [str(OBJCOPY), f"--dump-section={section}={output}", str(elf)],
            check=True,
            capture_output=True,
        )
        return hashlib.sha256(output.read_bytes()).hexdigest()[:12]


def run(binary: Path) -> tuple[int, bytes]:
    start = time.perf_counter_ns()
    proc = subprocess.run([str(binary), *ARGV], cwd=ROOT, capture_output=True, timeout=TIMEOUT)
    elapsed = time.perf_counter_ns() - start
    if proc.returncode != 0:
        raise RuntimeError(f"{binary} exited {proc.returncode}")
    return elapsed, proc.stdout


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    log = (OUT / "records.jsonl").open("w", encoding="utf-8")
    rng = random.Random(20261130)

    contexts = list(itertools.product(FUNC_ORDER, BLOCK_ORDER))
    print(f"contexts={len(contexts)} blocks={BLOCKS}", flush=True)

    pairs = []
    for idx, (fo, bo) in enumerate(contexts):
        tag = f"c{idx:02d}-{fo}-{bo}"
        common = [f"-reorder-functions={fo}", f"-reorder-blocks={bo}"]
        none = build(f"{tag}-none", common + ["-indirect-call-promotion=none"])
        allb = build(f"{tag}-all", common + ["-indirect-call-promotion=all"])
        print(
            f"[build] {tag} none={none.stat().st_size} all={allb.stat().st_size} "
            f"text_none={section_hash(none, '.text')} text_all={section_hash(allb, '.text')}",
            flush=True,
        )
        pairs.append((tag, "icp", none, allb))

    # Null group: rebuild the same configuration with a different output path, so
    # the two artifacts have identical machine code but different file identity.
    for idx, (fo, bo) in enumerate(contexts[:6]):
        tag = f"n{idx:02d}-{fo}-{bo}"
        common = [f"-reorder-functions={fo}", f"-reorder-blocks={bo}"]
        a = build(f"{tag}-a", common + ["-indirect-call-promotion=none"])
        b = build(f"{tag}-b", common + ["-indirect-call-promotion=none"])
        print(
            f"[build] {tag} a={a.stat().st_size} b={b.stat().st_size} "
            f"text_a={section_hash(a, '.text')} text_b={section_hash(b, '.text')}",
            flush=True,
        )
        pairs.append((tag, "null", a, b))

    expected = run(pairs[0][2])[1]
    for tag, kind, a, b in pairs:
        if run(a)[1] != expected or run(b)[1] != expected:
            raise RuntimeError(f"output mismatch in {tag}")

    for tag, kind, a, b in pairs:
        for _ in range(2):
            run(a)
            run(b)
        ratios = []
        for block in range(BLOCKS):
            if (block % 2) == 0:
                seq = [a, b]
            else:
                seq = [b, a]
            rng.shuffle(seq)
            times = {}
            for binary in seq:
                times[binary.name] = run(binary)[0]
            ratios.append(times[b.name] / times[a.name])
            log.write(
                json.dumps(
                    {
                        "context": tag,
                        "kind": kind,
                        "block": block,
                        "a": a.name,
                        "b": b.name,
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
