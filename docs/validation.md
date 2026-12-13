# 验证

## 1. 代码节比较

门控跳过后，受检可执行代码节与 `=none` 逐字节相同。表中列出各次实际比较的代码节。

| 程序 | 比较 | 可执行节 | 结果 |
| --- | --- | --- | --- |
| `llvm-objdump`（23 MB ELF） | `=auto` vs `=all` | `.text` / `.text.cold` | SHA256 前 12 位 `8c559a6b9764` / `d701c9baa12d`，**相同** |
| 同上 | `=auto` vs `=none` | `.text` | `8c559a6b9764` vs `b4fc62a07af2`，**不同 → 门控确实触发** |
| zstd | `=auto` vs `=none` | `.text` / `.text.cold` | `0d0cf0f01ac0` / `a494e9262cfb`，**相同** |
| SQLite | `=auto` vs `=none` | `.text` | `00c43963f249`，**相同** |
| SQLite | `=all`（强制） | `.text` | `d9343eb588cf`，**不同** |

门控日志：

```
objdump 自身 : 300520414 dynamic indirect calls over 71478636006 dynamic instructions (0.420%), threshold 0.050%: enabled
objdump llc  : 1052603160 dynamic indirect calls over 250236133350 dynamic instructions (0.421%), threshold 0.050%: enabled
zstd    : 2589 dynamic indirect calls over 3444269494 dynamic instructions (0.000%), threshold 0.050%: skipped
sqlite  : 3221325 dynamic indirect calls over 14069389390 dynamic instructions (0.023%), threshold 0.050%: skipped
```

## 2. 选项面（新颖性证据）

不带补丁的工具只有四个取值，且没有任何程序级门控参数：

```
--indirect-call-promotion=<value>
  =none          -   do not perform indirect call promotion
  =calls         -   perform ICP on indirect calls
  =jump-tables   -   perform ICP on jump tables
  =all           -   perform ICP on calls and jump tables
```

打上补丁后多出取值与参数：

```
  =auto          -   perform ICP on calls and jump tables when the profile shows enough indirect-call activity
--icp-auto-min-density=<uint>  - minimum number of dynamic indirect calls per 10,000 dynamic instructions
                                 for -indirect-call-promotion=auto to promote (default 5 = 0.05%)
```

补丁可移植性：`git apply --check` 在 `04e0e9c`（打补丁的树，反向校验通过）与 `653f42c`（主线树，正向校验通过）上都成功。

## 3. 程序行为不变

`=none` 和 `=all` 的程序标准输出 SHA256 相同。`llvm-objdump -d llc` 与 SQLite 基准负载各验证一对构建：

- objdump：`b93757ab9be37f05`（`=none` 与 `=all` 相同）
- SQLite：`7c777e9bf8f77405`

原实验虚拟机用随包的 `llvm-bolt` 和匹配 profile 复验四个场景。以 `cdsort`、`ext-tsp` 运行完整流水线，在两条反汇编命令上比较 `auto` 与 `all`，在 SQLite 和 zstd 上比较 `auto` 与 `none`。四组的 ELF 入口、程序头、带有 `SHF_ALLOC` 标记的节及其内容、标准输出 SHA256 均匹配。完整 ELF 文件含有差异，结构结论以装载节和程序头为范围。日志同时记录了二进制与原实验构建一致、补丁对原实验工作树反向校验通过。[宿主机复验日志](../results/runtime-verification.log)

## 4. lit 用例

新增 `bolt/test/X86/icp-auto.s`，覆盖三个分支：

1. 默认阈值下命中 → 日志 `enabled`，反汇编出现 `callq bar`；
2. `-icp-auto-min-density=20000`（200%）→ 日志 `skipped`，不出现 `callq bar`；
3. `--icp=none` → 不打印 auto 横幅。

实测：

```
$ ./bin/llvm-lit -v tools/bolt/test/X86/icp-auto.s
PASS: BOLT :: X86/icp-auto.s (1 of 1)
Total Discovered Tests: 1  Passed: 1 (100.00%)
```

## 5. 回归

带补丁的构建（`04e0e9c` + 补丁）跑完整 BOLT 测试套件：

```
Total Discovered Tests: 799
  Unsupported      : 269 (33.67%)
  Passed           : 529 (66.21%)
  Expectedly Failed:   1 (0.13%)
Failed: 0
```

对照：不带补丁的 `653f42c` 构建同一套件为 778 项 / 525 通过 / 252 不支持 / 1 预期失败 / 0 失败。

两次套件测试分别发现 799 和 778 项，均无意外失败。两次测试横跨不同上游提交，数量差包含上游测试集的变化和补丁新增的 `icp-auto.s`。本次回归统计使用 `04e0e9c + 补丁` 的构建，现有无补丁日志来自 `653f42c`。见[带补丁日志](../results/regression-patched.log)和[653f42c 日志](../results/regression-stock-653f42c.log)。

## 6. 默认行为不变

选项声明的默认值保持 `none`。对同一 `llvm-objdump` 输入使用相同的 `=none` 优化参数时，`04e0e9c + 补丁` 与 `653f42c` 无补丁构建产物的 `.text` 哈希前 12 位均为 `b4fc62a07af2`。
