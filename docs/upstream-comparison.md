# 查重与主线对照

## 主线适用性

2026 年 12 月 1 日核对 LLVM 主线 `b9193b38c0abe2668bfd4c4855da0b0e067769a2`。补丁修改的三个上游文件在该提交和实验基线 `04e0e9cc603537fbc16685f872fba17f937f90ff` 中具有相同的 Git blob ID。两版均有 `none`、`calls`、`jump-tables`、`all` 四个 ICP 取值。核对的主线源码里没有 `ICP_AUTO` 或 `icp-auto-min-density`，新增测试的目标路径也未被占用。[LLVM 主线对照](https://github.com/llvm/llvm-project/compare/04e0e9cc603537fbc16685f872fba17f937f90ff...b9193b38c0abe2668bfd4c4855da0b0e067769a2)

| 核对文件 | 主线与实验基线共有的 blob ID |
| --- | --- |
| `bolt/include/bolt/Core/BinaryFunction.h` | `cbe206ae8846477a763ca02e6825f4a143cb6cb9` |
| `bolt/lib/Core/BinaryFunctionProfile.cpp` | `bbc0713d308c475cd06cf4fad899a2619afcaa8c` |
| `bolt/lib/Passes/IndirectCallPromotion.cpp` | `3a86f18075ce488f835e1306a99ce91ddd6ac5e6` |

从所核对主线提交提取这些文件，并验证 blob ID 后，`git apply --check --verbose` 对补丁涉及的四个文件均通过。编译、回归和计时数据来自固定实验基线。

## 1. 方法与范围

| 手段 | 内容 |
| --- | --- |
| 源码审计 | `bolt/lib/Passes/IndirectCallPromotion.cpp`、`bolt/lib/Core/BinaryFunctionProfile.cpp`、`bolt/include/bolt/Core/BinaryFunction.h`，在 `04e0e9c`（打补丁的基线）与 `653f42c` 两个版本上核对 |
| 提交历史 | `git log -- bolt/lib/Passes/IndirectCallPromotion.cpp`（本仓库完整历史） |
| 选项面 | 两个版本 `--help-hidden` 中 `indirect-call-promotion` 的全部取值与相关阈值/别名 |
| 网页检索 | 上游 ICP 激活策略相关提交、以及真实项目如何启用 BOLT ICP 的配置示例 |
| 未覆盖 | 没有做穷尽的 PR/论文数据库检索；结论限定在上述审计范围内 |

## 2. 主线现状

`04e0e9c` 上该选项只有四个取值，全部是**手动开关**，没有任何程序级判据：

```
--indirect-call-promotion=<none|calls|jump-tables|all>      默认 none
```

相关的调优参数都作用在"已经决定要做 ICP"之后，且以**调用点**为单位：

| 选项 | 作用 |
| --- | --- |
| `-indirect-call-promotion-topn` / `-icp-calls-topn` | 每个调用点最多尝试几个目标 |
| `-icp-calls-total-percent-threshold` | 热门目标占该调用点总频次的比例 |
| `-icp-calls-remaining-percent-threshold` | 相对剩余未提升频次的比例 |
| `-icp-top-callsites` | 只考虑最热的一部分调用点 |
| `-indirect-call-promotion-use-mispredicts` | 用 mispredict 频率门控（需要 LBR 数据） |

## 3. 最接近的已有工作

| 工作 | 做了什么 | 与本提交的区别 |
| --- | --- | --- |
| 原始 ICP 支持（2016，`d74997c3`） | 引入 `-indirect-call-promotion` 与调用点级阈值（默认 90%） | 阈值决定"某调用点提升不提升"；整个 pass 仍需人工打开 |
| `[BOLT] Improve ICP activation policy and hot jt processing`（`f1fde441`） | 把单阈值改成 LLVM 风格的双阈值，改善**调用点**的激活判断 | 仍是调用点级；不回答"这段程序该不该做 ICP" |
| `[BOLT][AArch64] Support call ICP`（`c279890c`）、`Refuse to run IndirectCallPromotion pass`（`dddd0da8`） | 目标平台支持与拒绝 | 平台限制，与本设计无关 |
| `[BOLT] Fix iterator bugs`（`8215fb02`）、`ambiguous jump table entries`（`e665cf39`） | 正确性修复 | 与本设计无关 |
| 实际项目配置（例如 Chromium 的 clang/linux BOLT 参数） | 手工加 `-indirect-call-promotion=all -icp-topn=1` | 说明现实中"是否启用"仍靠人工判断 |

## 4. 本提交新增的内容

| 能力 | 主线 | 本提交 |
| --- | --- | --- |
| 程序级"是否值得做 ICP"的判据 | 无 | 间接调用执行次数 / 动态指令数，**优化前即可计算** |
| 对应选项 | 无 | `-indirect-call-promotion=auto` + `-icp-auto-min-density=<万分比>`（默认 5） |
| 低于阈值的行为 | 默认 `none` | `auto` 跳过 ICP，zstd、SQLite 的受检代码节与 `none` 相同 |
| 阈值依据 | 无 | 用所测负载的间接调用密度选取经验阈值，两条 `llvm-objdump` 命令触发，SQLite、zstd 跳过 |

新策略位于已有 ICP 变换之前，负责根据程序级 profile 决定是否启用该变换。查重范围限于上表列出的 LLVM BOLT 源码、选项和相关提交历史。

## 5. 参考链接

- 原始 ICP 提交：[d74997c3](https://github.com/llvm/llvm-project/commit/d74997c3ccf333161c4d6712bd1efde942ff61b6)
- 调用点激活策略改进：[f1fde441](https://github.com/llvm/llvm-project/commit/f1fde4415459573e59effe4b33854d46b8090556)
- BOLT ICP 头文件说明（阈值语义）：[IndirectCallPromotion.h](https://github.com/llvm/llvm-project/blob/04e0e9cc603537fbc16685f872fba17f937f90ff/bolt/include/bolt/Passes/IndirectCallPromotion.h)
- 手工启用 ICP 的真实配置示例：Chromium `tools/clang` 的 BOLT 参数（`-indirect-call-promotion=all -icp-topn=1`）
