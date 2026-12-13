# 计时输入

| 文件 | 来源和用途 |
| --- | --- |
| `objdump-self.fdata` | 已保存的自身反汇编 profile，匹配 Docker 构建上下文中的 `payload/workloads/objdump.reloc` |
| `llc` | 原实验机上的 Linux x86-64 ELF，用作反汇编输入。匹配的训练 profile 是 Docker 构建上下文中的 `payload/workloads/objdump.fdata` |
| `sqlite.orig` | 原实验机上的带重定位 SQLite 基准 ELF，静态链接 SQLite 3.50.4 |
| `sqlite.fdata` | SQLite 基准的匹配 profile，对应 `800001 120000 100` |
| `sqlite_alignment.c` | SQLite 基准驱动源码 |

从归档二进制重复计时的步骤见[复现指南](../docs/reproduction.md)。包根目录的 `SHA256SUMS` 覆盖这些文件，Docker 构建上下文内部的 `artifacts.sha256` 覆盖归档内的 ELF 和 profile。
