"""Analyse the multi-pair replication records.

Unit of analysis is the build pair, not the timing block: within a pair the
median ratio is taken first, then the pair medians are resampled to get a
confidence interval that includes build/layout luck.
"""

import json
import math
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def bootstrap_median(values: list[float], n: int = 20000, seed: int = 11) -> tuple[float, float, float]:
    rng = random.Random(seed)
    point = statistics.median(values)
    draws = sorted(statistics.median([rng.choice(values) for _ in values]) for _ in range(n))
    return point, draws[int(0.025 * n)], draws[int(0.975 * n)]


def bootstrap_mean_log(values: list[float], n: int = 20000, seed: int = 11) -> tuple[float, float, float]:
    logs = [math.log(v) for v in values]
    rng = random.Random(seed)
    point = statistics.fmean(logs)
    draws = sorted(statistics.fmean([rng.choice(logs) for _ in logs]) for _ in range(n))
    return point, draws[int(0.025 * n)], draws[int(0.975 * n)]


def main() -> None:
    rows = load(Path(sys.argv[1]))
    by_pair: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in rows:
        by_pair[(row["kind"], row["context"])].append(row["ratio"])

    groups: dict[str, list[float]] = {"icp": [], "null": []}
    print(f"{'context':28s} {'kind':5s} {'n':>3s} {'median':>8s} {'mean':>8s}  range")
    for (kind, context), ratios in sorted(by_pair.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        med = statistics.median(ratios)
        groups[kind].append(med)
        print(
            f"{context:28s} {kind:5s} {len(ratios):3d} {med:8.4f} "
            f"{statistics.fmean(ratios):8.4f}  {min(ratios):.4f}..{max(ratios):.4f}"
        )

    print()
    for kind, values in groups.items():
        if not values:
            continue
        med, lo, hi = bootstrap_median(values)
        gm, glo, ghi = bootstrap_mean_log(values)
        print(
            f"{kind:5s}  pairs={len(values):2d}  median={med:.4f} [{lo:.4f}, {hi:.4f}]  "
            f"geomean={math.exp(gm):.4f} [{math.exp(glo):.4f}, {math.exp(ghi):.4f}]  "
            f"sd(pair medians)={statistics.pstdev(values) * 100:.2f}%"
        )

    icp = groups["icp"]
    if icp:
        faster = sum(value < 1.0 for value in icp)
        slower = sum(value > 1.0 for value in icp)
        print(f"\nTested pairs with ratio>1 (B slower): {slower}/{len(icp)}")
        # The one-sided sign test uses pairs with a nonzero difference.
        non_tied = faster + slower
        p = sum(math.comb(non_tied, i) for i in range(faster, non_tied + 1)) / (2 ** non_tied)
        print(f"sign test: {faster}/{non_tied} non-tied pairs faster, one-sided p={p:.4f}")


if __name__ == "__main__":
    main()
