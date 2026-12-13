"""Relink an existing CMake/ninja target with --emit-relocs.

BOLT needs .rela.text to instrument or reorder functions. The prebuilt CMake
targets in this tree are linked without it, so this script replays the recorded
link command once with the flag added and writes <target>.reloc. LLVM_BUILD
overrides the build directory.
"""

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

BUILD = Path(os.environ.get("LLVM_BUILD", "/home/lx/Projects/bolt-course/build")).resolve()


def link_command(target: str) -> str:
    out = subprocess.run(
        ["ninja", "-t", "commands", target],
        cwd=BUILD,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip().splitlines()
    if not out:
        raise SystemExit(f"no link command recorded for {target}")
    return out[-1]


def main() -> None:
    target = sys.argv[1]
    cmd = link_command(target)
    # ninja records the rule as ": && <cc> ... && :"; keep only the compiler call.
    stages = [stage for stage in re.split(r"\s*&&\s*", cmd) if " -o " in f" {stage} "]
    if not stages:
        raise SystemExit(f"cannot isolate the link stage in: {cmd[:200]}")
    parts = shlex.split(stages[0])
    out_flag = len(parts) - 1 - parts[::-1].index("-o")
    parts[out_flag + 1] = parts[out_flag + 1] + ".reloc"
    print(f"relinking -> {parts[out_flag + 1]}", flush=True)
    parts.insert(1, "-Wl,--emit-relocs")
    subprocess.run(parts, cwd=BUILD, check=True)


if __name__ == "__main__":
    main()
