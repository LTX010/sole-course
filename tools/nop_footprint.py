"""Count NOP padding bytes inside code sections of BOLT-rewritten binaries.

Reclaimable padding upper bound for any padding/alignment-based mechanism.
"""

import re
import subprocess
import sys
from pathlib import Path

OBJDUMP = "/home/lx/Projects/bolt-course/build/bin/llvm-objdump"
LINE = re.compile(r"^\s*([0-9a-f]+):\s*((?:[0-9a-f]{2}\s)+)\s*(\S*)")
SECTIONS = (".text", ".text.hot", ".text.cold", ".text.unlikely")


def section_sizes(elf: Path) -> dict[str, int]:
    out = subprocess.run([OBJDUMP, "-h", str(elf)], capture_output=True, text=True, check=True).stdout
    sizes = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 6 and parts[1].startswith(".text"):
            try:
                sizes[parts[1]] = int(parts[2], 16)
            except ValueError:
                pass
    return sizes


def count_nops(elf: Path) -> tuple[int, int]:
    nop_bytes = 0
    total = 0
    out = subprocess.run([OBJDUMP, "-d", str(elf)], capture_output=True, text=True).stdout
    for line in out.splitlines():
        m = LINE.match(line)
        if not m:
            continue
        raw = m.group(2).split()
        mnemonic = m.group(3)
        total += len(raw)
        if mnemonic == "nop" or mnemonic.startswith("nop"):
            nop_bytes += len(raw)
    return nop_bytes, total


def main() -> None:
    for arg in sys.argv[1:]:
        elf = Path(arg)
        sizes = section_sizes(elf)
        nop, total = count_nops(elf)
        hot = sum(v for k, v in sizes.items() if "cold" not in k and "unlikely" not in k)
        print(f"{elf}")
        print(f"  sections: {sizes}")
        print(f"  disassembled bytes {total}, nop bytes {nop} ({100.0 * nop / max(total, 1):.2f}% of code)")
        print(f"  hot code bytes {hot}, nop share of hot {100.0 * nop / max(hot, 1):.2f}%")


if __name__ == "__main__":
    main()
