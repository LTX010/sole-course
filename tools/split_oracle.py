"""Compare BOLT fragment layout between two split strategies, per function.

Reads `llvm-nm --print-size` dumps of two BOLT outputs and reports, per function,
the hot/cold/warm byte split, then summarises how concentrated the difference is.
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

WARM = re.compile(r"^(?P<base>.+)\.warm(\.\d+)?$")
COLD = re.compile(r"^(?P<base>.+)\.cold(\.\d+)?$")


def load(path: Path) -> dict[str, int]:
    frags: dict[str, int] = defaultdict(int)
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        name, size = parts
        frags[name] += int(size, 16)
    return dict(frags)


def split_fragments(frags: dict[str, int]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = defaultdict(lambda: {"hot": 0, "cold": 0, "warm": 0})
    for name, size in frags.items():
        m = WARM.match(name)
        if m:
            out[m.group("base")]["warm"] += size
            continue
        m = COLD.match(name)
        if m:
            out[m.group("base")]["cold"] += size
            continue
        out[name]["hot"] += size
    return out


def main() -> None:
    a = split_fragments(load(Path(sys.argv[1])))
    b = split_fragments(load(Path(sys.argv[2])))
    base, other = (a, b) if len(sys.argv) < 4 else (b, a)

    total_a = sum(sum(v.values()) for v in a.values())
    total_b = sum(sum(v.values()) for v in b.values())
    print(f"total bytes: profile2={total_a:,} cdsplit={total_b:,}")
    print(
        "totals by kind (profile2): "
        f"hot={sum(v['hot'] for v in a.values()):,} "
        f"cold={sum(v['cold'] for v in a.values()):,} "
        f"warm={sum(v['warm'] for v in a.values()):,}"
    )
    print(
        "totals by kind (cdsplit) : "
        f"hot={sum(v['hot'] for v in b.values()):,} "
        f"cold={sum(v['cold'] for v in b.values()):,} "
        f"warm={sum(v['warm'] for v in b.values()):,}"
    )

    warm = {k: v["warm"] for k, v in b.items() if v["warm"]}
    print(f"\nfunctions with a warm fragment under cdsplit: {len(warm)}")
    print(f"warm bytes: {sum(warm.values()):,}")

    ranked = sorted(warm.items(), key=lambda kv: -kv[1])
    print("\ntop warm fragments (bytes, hot bytes of the same function):")
    for name, size in ranked[:12]:
        print(f"  {size:6,}  hot={b[name]['hot']:6,}  {name[:96]}")

    if ranked:
        total = sum(warm.values())
        top5 = sum(s for _, s in ranked[:5])
        top10 = sum(s for _, s in ranked[:10])
        print(f"\nconcentration: top5={top5 / total:.1%} top10={top10 / total:.1%} of warm bytes")

    # functions whose hot footprint shrinks when cdsplit is used
    shrink = []
    for name, vb in b.items():
        va = a.get(name)
        if va is None:
            continue
        delta = va["hot"] - vb["hot"]
        if delta > 0:
            shrink.append((delta, name, va["hot"], vb["hot"], vb["warm"], vb["cold"]))
    shrink.sort(reverse=True)
    print(f"\nfunctions whose hot footprint shrinks under cdsplit: {len(shrink)}")
    print(f"total hot bytes removed: {sum(d for d, *_ in shrink):,}")
    print("top hot-footprint reductions:")
    for delta, name, hot_a, hot_b, warm_b, cold_b in shrink[:10]:
        print(
            f"  -{delta:6,}  hot {hot_a:6,} -> {hot_b:6,}  warm={warm_b:5,} cold={cold_b:6,}  {name[:80]}"
        )

    out = {
        "total_bytes": {"profile2": total_a, "cdsplit": total_b},
        "warm_functions": len(warm),
        "warm_bytes": sum(warm.values()),
        "warm_top10": [{"name": n, "bytes": s} for n, s in ranked[:10]],
        "hot_shrink_functions": len(shrink),
        "hot_shrink_bytes": sum(d for d, *_ in shrink),
    }
    Path(sys.argv[3] if len(sys.argv) > 3 else "split-oracle.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
