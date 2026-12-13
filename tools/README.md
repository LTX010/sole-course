# 脚本

从提交包根目录运行 `uv run --no-project python tools/analyse_pairs.py results/replication-llc.jsonl` 可直接复算归档样本。Py 脚本使用标准库。宿主计时的可配置路径和参数见[复现](../docs/reproduction.md)。

## 测量框架

| 脚本 | 用途 |
| --- | --- |
| `pair_replication_abba.py` | 多对复制主脚本：按布局上下文构建 A/B 产物、构建零假设组、校验输出哈希、严格 ABBA 计时、逐块写 JSONL |
| `pair_replication.py` | 反汇编自身的配对脚本，使用固定种子随机安排块内顺序，逐一检查产物的标准输出 |
| `analyse_pairs.py` | 以构建对为单位统计，输出几何均值、bootstrap 区间和符号检验 |
| `candidate_pairs.py` | 历史候选重测，通过 `VARIANT` 切换对齐预算、关对齐、对齐边界和拆分策略 |
| `ab_headroom.py` | 单对快速 A/B（只用于筛查，不用于显著性结论） |

## 诊断与静态分析

| 脚本 | 用途 |
| --- | --- |
| `noise_analysis.py` | 从既有 JSONL 重算噪声底与达到给定精度所需的配对块数 |
| `nop_footprint.py` | 统计 ELF 的 NOP 字节与代码足迹（用于估算机制作用量） |
| `split_oracle.py` | 比较两种拆分策略的逐函数片段尺寸（hot/cold/warm），给出差异集中度 |

## 构建与准备

| 脚本 | 用途 |
| --- | --- |
| `relink_with_relocs.py` | 用 `--emit-relocs` 重链目标程序，通过 `LLVM_BUILD` 指定 Ninja 构建目录 |
| `screen_objdump.sh` | 插桩 → 采 profile → 优化，一次跑完（llvm-objdump 负载） |
| `prep_wl2b.sh` | 为第二个负载（反汇编 llc）重建插桩与 profile |
| `prep_sql.sh` | 为 SQLite 负载重建插桩与 profile |
| `build_align_sweep.sh` | 只改块对齐边界重建变体（zstd） |
| `build_objdump_align.sh` | 同上，llvm-objdump 负载 |
| `build_objdump_ablation.sh` | 拆分/重排/尾复制/拆分策略的消融变体 |
| `build_objdump_attrib.sh` | 纯重写与默认关闭开关的变体 |
| `time_align_sweep.sh` | 对齐变体的配对计时 |
| `run_candidates.sh` | 依次跑四个旧候选重测 |
| `sql_gate_check.sh` | 验证 SQLite 上门控跳过且产物逐字节一致 |

## 补丁相关

| 脚本 | 用途 |
| --- | --- |
| `apply_icp_auto.py` | 把 ICP 门控的改动应用到 worktree（按锚点替换，失败即中止） |

`pair_replication.py` 和 `pair_replication_abba.py` 通过 `BOLT_ROOT`、`BOLT`、`LLVM_OBJCOPY`、`PROG`、`DATA_FILE`、`OUT_DIR` 和 `WORKLOAD_ARGS` 读取实验环境。筛查、旧候选重测和静态诊断保留课程实验树中的 `/home/lx/Projects/bolt-course`、`/tmp` 和相关工具位置，供回溯当时的流程。
