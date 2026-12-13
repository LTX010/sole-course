"""Noise floor and required sample size for the existing Zstd/SQLite timing records.

Reads the archived per-run JSONL records, rebuilds paired per-block ratios, and
reports the observed dispersion plus the number of paired blocks needed to
resolve a given effect size at 95% confidence.
"""

import json
import math
import random
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def paired_ratios(rows: list[dict], base: str, other: str, key) -> list[float]:
    blocks: dict[tuple, dict[str, float]] = {}
    for row in rows:
        if row.get("phase") == "warmup" or row.get("status", "ok") != "ok":
            continue
        blocks.setdefault(key(row), {})[row["group"]] = row["elapsed_ns"]
    ratios = []
    for groups in blocks.values():
        if base in groups and other in groups and groups[base] > 0:
            ratios.append(groups[other] / groups[base])
    return ratios


def bootstrap(ratios: list[float], seed: int = 7, n: int = 20000) -> tuple[float, float, float]:
    rng = random.Random(seed)
    med = statistics.median(ratios)
    draws = sorted(statistics.median([rng.choice(ratios) for _ in ratios]) for _ in range(n))
    return med, draws[int(0.025 * n)], draws[int(0.975 * n)]


def blocks_for(sd_log: float, half_width: float, z: float = 1.96) -> int:
    """Paired blocks needed so the 95% CI half-width reaches `half_width`."""
    return math.ceil((z * sd_log / half_width) ** 2)


def report(name: str, ratios: list[float]) -> None:
    sd_log = statistics.stdev(math.log(r) for r in ratios) if len(ratios) > 1 else 0.0
    med, lo, hi = bootstrap(ratios)
    print(f"\n== {name} ==  pairs={len(ratios)}")
    print(f"   median {med:.4f}  95% CI [{lo:.4f}, {hi:.4f}]  observed half-width {(hi - lo) / 2:.4f}")
    print(f"   per-block log-ratio SD {sd_log * 100:.2f}%")
    for target in (0.02, 0.01, 0.005, 0.0025):
        print(f"   blocks needed for +/-{target * 100:.2f}%: {blocks_for(sd_log, target)}")


def main() -> None:
    formal = load_jsonl(ROOT / "alignment-files/results/formal-runs.jsonl")
    key = lambda r: (r["input"], r["session"], r["block"])
    print(f"Zstd formal rows={len(formal)}")
    for base, other in (("A", "B"), ("A", "B0"), ("C", "D")):
        for inp in ("holdout1", "holdout2"):
            rows = [r for r in formal if r["input"] == inp]
            report(f"zstd {inp} {other}/{base}", paired_ratios(rows, base, other, key))

    sqlite = load_jsonl(ROOT / "探索实验/数据/sqlite-dev-stock.jsonl")
    skey = lambda r: (r["measurement"], r["seed"], r["block"])
    print(f"\nSQLite dev-stock rows={len(sqlite)}")
    for base, other in (("B-800-16", "B-1600-16"), ("B-800-16", "B-0-16")):
        report(f"sqlite {other}/{base}", paired_ratios(sqlite, base, other, skey))


if __name__ == "__main__":
    main()
