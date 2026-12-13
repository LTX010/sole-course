# 容器化验收

`bolt-icp:course` 的平台是 `linux/amd64`。从包根目录在 Linux x86-64 主机上运行以下命令，使用已导出的镜像离线验收。按主机权限配置决定是否在 `docker` 命令前加 `sudo`。

```bash
sha256sum -c SHA256SUMS
docker load -i docker/docker-image.tar.gz
for mode in structure quick full; do
  docker run --rm --network none --platform linux/amd64 bolt-icp:course "$mode"
done
```

## 检查项

| 档位 | 检查项 |
| --- | --- |
| `structure` | 校验 payload 哈希，并在 `--help-hidden` 中查找 `=auto` 和 `-icp-auto-min-density` |
| `quick` | 加跑低密度 zstd。`=auto` 与 `=none` 的 `.text` SHA256 相同，`=all` 不同，日志含 `skipped` |
| `full` | 加跑高密度 llvm-objdump。`=auto` 与 `=all` 的 `.text` SHA256 相同，`=none` 不同，日志含 `enabled` |

原实验机上的三档检查都在 `--network none` 下执行并成功退出。各档日志包含完整哈希。[structure 日志](../docker/verification/structure.log) · [quick 日志](../docker/verification/quick.log) · [full 日志](../docker/verification/full.log)

| 负载 | 间接调用 / 动态指令 | 日志结论 |
| --- | ---: | --- |
| zstd | 2,589 / 3,444,269,494 | `skipped` |
| llvm-objdump | 1,052,603,160 / 250,236,133,350 | `enabled` |

`check.sh` 使用 `-align-blocks -block-alignment=16`，所以这里的 `.text` 哈希对应最小验收参数集。用与 `llc` 场景匹配的 objdump profile 校验高密度路径。在课程虚拟机上也用归档中的同一 payload 原生运行了 `full`。宿主机使用完整流水线参数的结构比较与运行校验见[宿主机复验日志](../results/runtime-verification.log)。

## 镜像和构建上下文

| 文件 | 内容 |
| --- | --- |
| `docker-image.tar.gz` | 保存后的 Docker 镜像，74,657,691 字节，OCI 索引摘要前缀为 `sha256:e62d4984` |
| `docker-context.tar.gz` | 完整构建上下文，32,397,417 字节，含 `Dockerfile`、`check.sh`、`artifacts.sha256` 和 `payload/` |
| `payload/`（位于上下文归档内） | 补丁版 `llvm-bolt`、`llvm-objcopy`、带 `.rela.text` 的 zstd 和 llvm-objdump、匹配 profile 以及五个运行库 |
| `stage-context.sh` | 从课程实验构建树重新收集 payload 并生成上下文 |
| `package-image.sh` | 使用上下文归档构建、执行三档验收并导出镜像及校验值 |

基础镜像为 `ubuntu:26.04`，提供 glibc。其余运行库 `libstdc++`、`libgcc_s`、`libz`、`libzstd` 和 `liblzma` 随上下文打包。Dockerfile 无额外软件包下载步骤。

重建需要本地已有 `ubuntu:26.04` 的 amd64 镜像或能访问镜像仓库。直接从上下文归档构建。

```bash
docker build --platform linux/amd64 -t bolt-icp:course - < docker/docker-context.tar.gz
docker run --rm --network none --platform linux/amd64 bolt-icp:course full
```

运行 `bash docker/package-image.sh` 可执行同样的构建、三档检查和导出流程，并把新镜像、哈希和验收日志写回 `docker/`。有课程实验树时，可设置 `BC` 为工作目录、`OBJD_ON` 为 objdump profile 路径，再运行 `bash docker/stage-context.sh` 重新生成构建上下文。
