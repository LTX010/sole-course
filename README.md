# LLVM BOLT 间接调用提升的 profile 门控

本项目为 BOLT 的间接调用提升（ICP）增加 `-indirect-call-promotion=auto`。BOLT 从已有 profile 估算整程序的动态间接调用密度，达到阈值后执行已有的 ICP 流程，低于阈值则跳过。默认阈值为 0.05%，可用 `-icp-auto-min-density` 按每万条动态指令的间接调用次数调整。

| 提交材料 | 内容 |
| --- | --- |
| [设计文档](docs/design.md) | 问题、门控算法、补丁实现、实验结果及适用边界 |
| [源码补丁](patch/indirect-call-promotion-auto.patch) | LLVM BOLT 改动及 `X86/icp-auto.s` 回归用例 |
| [Docker 镜像](docker/docker-image.tar.gz) | Linux x86-64 离线镜像，含 `llvm-bolt`、测试负载、profile 和验收脚本 |
| [Docker 构建上下文](docker/docker-context.tar.gz) | 可重新构建验收镜像的独立上下文 |
| [复现指南](docs/reproduction.md) | 源码构建、容器验收和计时复算 |
| [计时输入](workloads/README.md) | 复跑原实验所需的 ELF 与匹配 profile |
| [原始结果与统计](results/summary.md) | 576 条逐块计时数据、汇总与回归日志 |

## 实验结果

每个动态密度较高的场景使用 12 个布局配置。表中的计时是强制 ICP（`all`）与关闭 ICP（`none`）的对比，另通过代码节哈希及门控日志验证 `auto` 的行为。

| 负载 | profile 密度 | `all/none` 耗时比（95% bootstrap 区间） | `auto` |
| --- | ---: | --- | --- |
| `llvm-objdump` 反汇编自身 | 0.420% | 0.9869 [0.9767, 0.9973] | 触发，受检代码节与 `all` 相同 |
| `llvm-objdump` 反汇编 `llc` | 0.421% | 0.9775 [0.9697, 0.9860] | 触发，受检代码节与 `all` 相同 |
| SQLite 内存查询 | 0.023% | 0.9932 [0.9802, 1.0031] | 跳过，受检代码节与 `none` 相同 |
| zstd 压缩 | 0.000075% | 结构验证 | 跳过，受检代码节与 `none` 相同 |

两个 `llvm-objdump` 场景的耗时分别减少 **1.31%** 和 **2.25%**。0.05% 是在这批负载上使用的经验阈值。性能数据和镜像来自固定实验基线 `04e0e9cc603537fbc16685f872fba17f937f90ff`。主线对照和补丁检查见[查重记录](docs/upstream-comparison.md)。

在原实验虚拟机复验时，两个高密度场景的 `auto`/ `all`，以及 SQLite 和 zstd 的 `auto`/ `none`，均具有相同的程序头、装载节和标准输出哈希。[宿主机复验日志](results/runtime-verification.log)

## 离线验收

在解压后的提交目录中运行以下命令，Docker 需要可运行 Linux x86-64 容器。

```bash
sha256sum -c SHA256SUMS
docker load -i docker/docker-image.tar.gz
docker run --rm --network none bolt-icp:course full
```

`full` 检查新选项、zstd 跳过、`llvm-objdump` 触发及各自的 `.text` 哈希关系。镜像内验收记录见 [full.log](docker/verification/full.log)。用已有原始数据复算两组主要结果。

```bash
uv run --no-project python tools/analyse_pairs.py results/replication-self.jsonl
uv run --no-project python tools/analyse_pairs.py results/replication-llc.jsonl
```

[验证](docs/validation.md)、[实验方法](docs/experiments.md)、[容器说明](docs/docker.md)和[研究过程](docs/project-history.md)提供完整记录。[附录](appendix/)保留早期筛查与旧方案重测。随包软件的许可说明见 [LICENSES](LICENSES/)。
