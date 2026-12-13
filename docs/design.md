# LLVM BOLT 间接调用提升的 profile 门控

## 问题与贡献

BOLT 的间接调用提升（ICP）为热目标加入比较和直接调用，并保留原来的间接路径。ICP 可以减少动态间接调用，但比较分支和额外代码也有成本。在所核对的主线版本里，默认值为 `none`，另外三个显式取值为 `calls`、`jump-tables` 和 `all`。主线已有调用点级的目标频率阈值和热点调用点选择。

本补丁增加了程序级的启用判据和 `-indirect-call-promotion=auto`（别名 `-icp=auto`）。程序级判据决定是否进入已有的 ICP 流程。进入后继续用主线的调用点选择规则。主线源码、选项与补丁适用性核对见[查重与主线对照](upstream-comparison.md)。

## 设计与实现

门控扫描有 profile 的函数，跳过执行计数为零或未知的基本块。每个基本块的非伪指令数乘以该块执行次数，累加得到动态指令数。对识别出的间接调用，累加 `CallProfile` 的目标计数，缺少该注解时使用所在基本块的执行计数。归一化后以每万条动态指令的间接调用数与阈值比较。

```text
命中条件 = 动态指令数 > 0
           且 10000 × 动态间接调用数 ≥ 阈值 × 动态指令数
```

`-icp-auto-min-density` 的默认值为 5，即 0.05%。命中时使用 `all` 的提升路径。x86-64 处理调用和跳表，AArch64 只处理调用。未命中时，`IndirectCallPromotion::runOnFunctions` 提前返回。日志记录两个计数、阈值及 `enabled` 或 `skipped`。默认选项仍为 `none`。

| 补丁位置 | 改动 |
| --- | --- |
| `bolt/include/bolt/Core/BinaryFunction.h` | 声明 `ICP_AUTO` 枚举值 |
| `bolt/lib/Core/BinaryFunctionProfile.cpp` | 注册 `auto` 取值与帮助文本 |
| `bolt/lib/Passes/IndirectCallPromotion.cpp` | 注册阈值、计算密度、基于判据进入或跳过 ICP |
| `bolt/test/X86/icp-auto.s` | 测试默认阈值命中、高阈值跳过以及 `none` 的日志表现 |

## 实验与适用范围

在 Linux x86-64 上使用 BOLT 插桩收集 profile。计时在每个布局配置内比较 `none` 与强制 `all`，以构建对为统计单位。通过同参数的重复构建测量波动，并单独验证 `auto` 的门控日志和代码节哈希。

| 负载 | 动态间接调用密度 | `all/none` 耗时比及 95% bootstrap 区间 | 门控状态 |
| --- | ---: | --- | --- |
| `llvm-objdump` 反汇编自身 | 0.420% | 0.9869 [0.9767, 0.9973] | 命中 |
| `llvm-objdump` 反汇编 `llc` | 0.421% | 0.9775 [0.9697, 0.9860] | 命中 |
| SQLite 内存查询 | 0.023% | 0.9932 [0.9802, 1.0031] | 跳过 |
| zstd 压缩 | 0.000075% | 结构验证 | 跳过 |

两个高密度场景各有 12 个布局配置，其中各 10 对在强制开启后更快。几何平均耗时分别减少 1.31% 和 2.25%。在宿主机复验中，两条反汇编命令的 `auto` 产物与 `all` 的 ELF 入口、程序头和装载节相同。SQLite 和 zstd 低于阈值，`auto` 跳过，受检装载内容和布局与 `none` 相同。四个场景的标准输出哈希均匹配。SQLite 强制开启时的计时区间覆盖 1。[宿主机复验日志](../results/runtime-verification.log)

新 lit 用例通过。带补丁构建的 BOLT 回归日志记录 799 项，其中 529 项通过、269 项不支持、1 项预期失败，意外失败为 0。Docker 提供上述门控行为的一高一低离线验收。详见[实验方法](experiments.md)、[验证记录](validation.md)及[原始数据](../results/summary.md)。

## 局限

- 两个有效场景共用 `llvm-objdump`，且部分布局配置生成相同机器码。0.05% 是这批样本上的经验阈值，临近阈值及其他程序上的收益仍需验证。
- 结果基于插桩 profile 与 Linux x86-64 虚拟机，没有 AArch64 实验和硬件事件计数。训练输入变化、profile 覆盖率以及目标可预测性都会影响门控的适用性。
- 运行时间收益来自 `all/none` 对比。在 `cdsort/ext-tsp` 布局下另验了 `auto` 的装载节和标准输出。
- 计数累加和比较使用 `uint64_t`。极大的 profile 计数或自定义阈值可能使中间乘积溢出。本批实验的计数在安全范围内。
- 性能、完整回归和容器基于固定的 LLVM 提交。对更新主线进行的是源码与补丁检查，版本信息见[复现指南](reproduction.md)。
