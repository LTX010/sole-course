"""Apply the ICP auto-gating changes to the BOLT worktree.

Three edits: enum value, option registration, and the density gate in the pass.
Each anchor must match exactly once, otherwise nothing is written.
"""

import sys
from pathlib import Path

WT = Path("/home/lx/Projects/bolt-course/worktrees/alignment-budget")

EDITS = [
    (
        WT / "bolt/include/bolt/Core/BinaryFunction.h",
        """  ICP_JUMP_TABLES, /// Perform ICP on jump tables.
  ICP_ALL          /// Perform ICP on calls and jump tables.
};""",
        """  ICP_JUMP_TABLES, /// Perform ICP on jump tables.
  ICP_ALL,         /// Perform ICP on calls and jump tables.
  ICP_AUTO         /// Perform ICP when the profile is dense enough.
};""",
    ),
    (
        WT / "bolt/lib/Core/BinaryFunctionProfile.cpp",
        """        clEnumValN(ICP_ALL, "all", "perform ICP on calls and jump tables")),""",
        """        clEnumValN(ICP_ALL, "all", "perform ICP on calls and jump tables"),
        clEnumValN(ICP_AUTO, "auto",
                   "perform ICP on calls and jump tables when the profile "
                   "shows enough indirect-call activity")),""",
    ),
    (
        WT / "bolt/lib/Passes/IndirectCallPromotion.cpp",
        """extern cl::opt<unsigned> ExecutionCountThreshold;
""",
        """extern cl::opt<unsigned> ExecutionCountThreshold;

static cl::opt<unsigned> ICPAutoMinDensity(
    "icp-auto-min-density",
    cl::desc("minimum number of dynamic indirect calls per 10,000 dynamic "
             "instructions for -indirect-call-promotion=auto to promote "
             "(default 5 = 0.05%)"),
    cl::init(5), cl::cat(BoltOptCategory));
""",
    ),
    (
        WT / "bolt/lib/Passes/IndirectCallPromotion.cpp",
        """Error IndirectCallPromotion::runOnFunctions(BinaryContext &BC) {
  if (opts::ICP == ICP_NONE)
    return Error::success();
""",
        """/// Count the dynamic instructions and dynamic indirect-call executions that
/// the profile accounts for, and decide whether indirect calls are frequent
/// enough to make promotion worthwhile.
static bool hasDenseIndirectCalls(BinaryContext &BC, unsigned MinDensity,
                                  uint64_t &IndirectCalls,
                                  uint64_t &DynamicInstructions) {
  IndirectCalls = 0;
  DynamicInstructions = 0;
  for (auto &BFI : BC.getBinaryFunctions()) {
    BinaryFunction &BF = BFI.second;
    if (!BF.hasProfile())
      continue;
    for (BinaryBasicBlock &BB : BF) {
      const uint64_t Count = BB.getKnownExecutionCount();
      if (!Count)
        continue;
      DynamicInstructions += Count * BB.getNumNonPseudos();
      for (MCInst &Inst : BB) {
        if (!BC.MIB->isCall(Inst) || BC.MIB->getTargetSymbol(Inst))
          continue;
        const auto ICSP = BC.MIB->tryGetAnnotationAs<IndirectCallSiteProfile>(
            Inst, "CallProfile");
        if (!ICSP) {
          IndirectCalls += Count;
          continue;
        }
        for (const IndirectCallProfile &CSP : ICSP.get())
          IndirectCalls += CSP.Branches;
      }
    }
  }
  if (!DynamicInstructions)
    return false;
  return IndirectCalls * 10000ULL >=
         static_cast<uint64_t>(MinDensity) * DynamicInstructions;
}

Error IndirectCallPromotion::runOnFunctions(BinaryContext &BC) {
  if (opts::ICP == ICP_NONE)
    return Error::success();

  if (opts::ICP == ICP_AUTO) {
    uint64_t IndirectCalls = 0;
    uint64_t DynamicInstructions = 0;
    const bool Dense = hasDenseIndirectCalls(BC, opts::ICPAutoMinDensity,
                                            IndirectCalls, DynamicInstructions);
    const double Density = DynamicInstructions
                               ? (100.0 * IndirectCalls) / DynamicInstructions
                               : 0.0;
    BC.outs() << "BOLT-INFO: ICP auto: " << IndirectCalls
              << " dynamic indirect calls over " << DynamicInstructions
              << " dynamic instructions (" << format("%.3f", Density)
              << "%), threshold " << format("%.3f", opts::ICPAutoMinDensity / 100.0)
              << "%: " << (Dense ? "enabled" : "skipped") << '\\n';
    if (!Dense)
      return Error::success();
  }
""",
    ),
    (
        WT / "bolt/lib/Passes/IndirectCallPromotion.cpp",
        """  const bool OptimizeCalls = (opts::ICP == ICP_CALLS || opts::ICP == ICP_ALL);""",
        """  const bool OptimizeCalls = (opts::ICP == ICP_CALLS ||
                              opts::ICP == ICP_ALL || opts::ICP == ICP_AUTO);""",
    ),
    (
        WT / "bolt/lib/Passes/IndirectCallPromotion.cpp",
        """  const bool OptimizeJumpTables =
      (opts::ICP == ICP_JUMP_TABLES || opts::ICP == ICP_ALL) && !BC.isAArch64();""",
        """  const bool OptimizeJumpTables =
      (opts::ICP == ICP_JUMP_TABLES || opts::ICP == ICP_ALL ||
       opts::ICP == ICP_AUTO) &&
      !BC.isAArch64();""",
    ),
]


def main() -> None:
    originals = {}
    for path, old, new in EDITS:
        text = originals.get(path) or path.read_text(encoding="utf-8")
        count = text.count(old)
        if count != 1:
            sys.exit(f"anchor found {count} times in {path}:\n{old[:120]}")
        originals[path] = text.replace(old, new)
    for path, text in originals.items():
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")


if __name__ == "__main__":
    main()
