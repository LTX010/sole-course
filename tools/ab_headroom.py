"""Paired A/B headroom screening: does BOLT itself buy anything on this workload?

Measures whatever binaries are passed in the same process/argv, alternating order,
and reports paired time ratios against the first binary plus a bootstrap CI.
"""

import json
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

TIMEOUT = 600


def run(binary: str, argv: list[str]) -> tuple[int, str]:
    start = time.perf_counter_ns()
    result = subprocess.run([binary, *argv], capture_output=True, timeout=TIMEOUT)
    elapsed = time.perf_counter_ns() - start
    if result.returncode != 0:
        raise RuntimeError(f"{binary} exited {result.returncode}: {result.stderr[:400]!r}")
    return elapsed, result.stdout.decode("utf-8", "backslashreplace")


def bootstrap_ratio(ratios: list[float], seed: int = 20261130, n: int = 20000) -> tuple[float, float, float]:
    rng = random.Random(seed)
    medians = []
    for _ in range(n):
        sample = [rng.choice(ratios) for _ in ratios]
        medians.append(statistics.median(sample))
    medians.sort()
    return statistics.median(ratios), medians[int(0.025 * n)], medians[int(0.975 * n)]


def main() -> None:
    specs = [s.split("=", 1) for s in sys.argv[1:] if "=" in s]
    argv = [s for s in sys.argv[1:] if "=" not in s]
    binaries = {name: path for name, path in specs}
    names = list(binaries)
    base = names[0]

    warm = 3
    pairs = 20
    for _ in range(warm):
        for path in binaries.values():
            run(path, argv)
    expected = run(binaries[base], argv)[1]

    samples: dict[str, list[float]] = {n: [] for n in names[1:]}
    rows = []
    for i in range(pairs):
        order = names if i % 2 == 0 else list(reversed(names))
        block = {}
        for name in order:
            elapsed, stdout = run(binaries[name], argv)
            if stdout != expected:
                raise RuntimeError(f"output mismatch for {name}")
            block[name] = elapsed
        for name in names[1:]:
            samples[name].append(block[name] / block[base])
        rows.append(block)

    print(f"base={base} argv={argv} pairs={pairs}")
    for name, ratios in samples.items():
        point, lo, hi = bootstrap_ratio(ratios)
        print(
            f"{name}/{base}: median {point:.4f}  95% CI [{lo:.4f}, {hi:.4f}]  "
            f"per-pair {min(ratios):.4f}..{max(ratios):.4f}"
        )
    print("raw_ms:", json.dumps({n: [round(v / 1e6, 1) for v in r] for n, r in [(names[0], [x[names[0]] for x in rows])] + [(n, [x[n] for x in rows]) for n in names[1:]]}))


if __name__ == "__main__":
    main()
