# 结果汇总

比值 = B/A，小于 1 表示 B 组更快。统计单位是构建对（一个布局上下文），区间为对间 bootstrap，符号检验为单侧。主表的性能计时比较 A 组 `=none` 和 B 组 `=all`，`=auto` 另做结构验证。两条高密度负载均运行 `llvm-objdump`。密度取自所用 profile 的门控日志。[宿主机复验日志](runtime-verification.log)

## 主结论

| 负载 | 门控密度 | 构建对 | 几何均值 | 95% 区间 | 更快对数 | 符号检验 | 零假设组 |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| objdump 反汇编自身 | 0.42% | 12 | 0.9869 | [0.9767, 0.9973] | 10/12 | 0.019 | 0.9981 [0.9887, 1.0081] |
| objdump 反汇编 llc | 0.421% | 12 | 0.9775 | [0.9697, 0.9860] | 10/12 | 0.019 | 1.0098 [1.0028, 1.0168] |
| SQLite 基准 | 0.023% | 12 | 0.9932 | [0.9802, 1.0031] | 8/12 | 0.194 | 1.0055 [0.9859, 1.0306] |
| zstd 压缩 | 0.000075% | — | — | — | — | — | — |

## 结构验证（受检可执行代码节）

| 程序 | `=auto` vs `=none` | `=auto` vs `=all` |
| --- | --- | --- |
| llvm-objdump | 不同（门控触发） | 逐字节相同 |
| SQLite | 逐字节相同（门控跳过） | 不同 |
| zstd | 逐字节相同（门控跳过） | — |

## 逐上下文（objdump 反汇编自身）

| 上下文 | 比值 | 上下文 | 比值 |
| --- | ---: | --- | ---: |
| hfsort / ext-tsp | 0.9759 | hfsort+ / cache | 1.0251 |
| hfsort / cache+ | 0.9636 | hfsort+ / normal | 0.9974 |
| hfsort / cache | 0.9989 | cdsort / ext-tsp | 0.9735 |
| hfsort / normal | 0.9845 | cdsort / cache+ | 0.9988 |
| hfsort+ / ext-tsp | 0.9894 | cdsort / cache | 1.0016 |
| hfsort+ / cache+ | 0.9817 | cdsort / normal | 0.9542 |

## 旧候选重测

| 候选 | 几何均值 | 95% 区间 | 更快对数 | 判定 |
| --- | ---: | --- | ---: | --- |
| 对齐预算 0→32 B | 0.9862 | [0.9636, 1.0004] | 4/8 | 无可靠效应 |
| 关块对齐 | 0.9983 | [0.9787, 1.0185] | 3/8 | 未检出显著效应 |
| 对齐边界 16→32 B | 0.9972 | [0.9821, 1.0095] | 4/8 | 未检出显著效应 |
| 拆分策略 cdsplit | 0.9941 | [0.9770, 1.0117] | 6/8 | 无显著效应 |

## 原始数据

| 文件 | 内容 |
| --- | --- |
| `replication-self.jsonl` | objdump 反汇编自身，12 上下文 × 8 块 + 6 零假设对（块内随机顺序） |
| `replication-llc.jsonl` | objdump 反汇编 llc，12 上下文 × 6 块 + 4 零假设对（严格 ABBA） |
| `replication-sqlite.jsonl` | SQLite，12 上下文 × 6 块 + 4 零假设对（严格 ABBA） |
| `retest-budget.jsonl` | 对齐预算 0→32 B，8 上下文 × 6 块 + 2 零假设对 |
| `retest-alignoff.jsonl` | 关块对齐 |
| `retest-align32.jsonl` | 对齐边界 16→32 B |
| `retest-cdsplit.jsonl` | 拆分策略 profile2→cdsplit |

从提交目录执行 `uv run --no-project python tools/analyse_pairs.py results/replication-self.jsonl` 可以复算反汇编自身的计时统计。将参数换为其他 JSONL 路径可复算对应实验。
