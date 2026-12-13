# 复现

从提交包根目录开始。原始计时可直接复算，门控行为可在 Linux x86-64 容器中离线检查。重新计时使用随包归档产物，从源码构建另需 LLVM 源码和构建工具。[容器验收](docker.md)

## 1. 复算原始计时

分析脚本只使用 Python 标准库。在已安装 `uv` 和受支持 Python 的环境中运行。

```bash
for records in results/replication-*.jsonl results/retest-*.jsonl; do
  printf '\n%s\n' "$records"
  uv run --no-project python tools/analyse_pairs.py "$records"
done
```

`a_ns` 和 `b_ns` 是一组配对用时，`ratio` 为 B/A。脚本先取每个布局上下文的块比值中位数，再对这些中位数计算几何均值和 bootstrap 区间，并给出单侧符号检验和同配置对照统计。[结果汇总](../results/summary.md)

## 2. 用归档产物在宿主机重复配对计时

在 Linux x86-64 和与原实验兼容的运行环境中，从提交包根目录执行。原实验在 Ubuntu 上运行，绑核测试使用 AMD Ryzen 7 9700X 虚拟机的 vCPU 0。用 `CPU` 指定主机可用的一颗 CPU。临时目录保存各布局的重写产物和逐块记录，需要留足磁盘空间。

```bash
(
  set -e
  SUBMISSION=$PWD
  TIMING=$(mktemp -d)
  tar -xzf "$SUBMISSION/docker/docker-context.tar.gz" -C "$TIMING"
  PAYLOAD=$TIMING/payload
  (cd "$PAYLOAD" && sha256sum -c "$TIMING/artifacts.sha256")

  CPU=${CPU:-0}
  export LD_LIBRARY_PATH="$PAYLOAD/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  export BOLT_ROOT="$TIMING" BOLT="$PAYLOAD/bin/llvm-bolt" LLVM_OBJCOPY="$PAYLOAD/bin/llvm-objcopy"
  export PROG="$PAYLOAD/workloads/objdump.reloc"

  DATA_FILE="$SUBMISSION/workloads/objdump-self.fdata" OUT_DIR="$TIMING/measure-self" \
    WORKLOAD_ARGS="-d:$PROG" BLOCKS=8 \
    taskset -c "$CPU" uv run --no-project python "$SUBMISSION/tools/pair_replication.py"

  DATA_FILE="$PAYLOAD/workloads/objdump.fdata" OUT_DIR="$TIMING/measure-llc" \
    WORKLOAD_ARGS="-d:$SUBMISSION/workloads/llc" BLOCKS=6 NULLS=4 \
    taskset -c "$CPU" uv run --no-project python "$SUBMISSION/tools/pair_replication_abba.py"

  install -m 0755 "$SUBMISSION/workloads/sqlite.orig" "$TIMING/sqlite.orig"
  PROG="$TIMING/sqlite.orig" DATA_FILE="$SUBMISSION/workloads/sqlite.fdata" \
    OUT_DIR="$TIMING/measure-sqlite" WORKLOAD_ARGS=800001:120000:100 BLOCKS=6 NULLS=4 \
    taskset -c "$CPU" uv run --no-project python "$SUBMISSION/tools/pair_replication_abba.py"

  for name in self llc sqlite; do
    uv run --no-project python "$SUBMISSION/tools/analyse_pairs.py" "$TIMING/measure-$name/records.jsonl"
  done
  printf 'Results: %s\n' "$TIMING"
)
```

计时比较相同布局配置下的 `=none` 与 `=all`。脚本在计时前核对标准输出，容器另行验证门控触发时 `=auto` 与 `=all` 的 `.text` 相同。第一轮采用固定种子随机安排块内顺序，后两轮采用交替顺序。宿主机配置和运行条件会影响用时。[计时协议与实验结果](experiments.md)

## 3. 从源码构建

下列命令从固定的 LLVM 提交构建补丁版，要求 Git、CMake、Ninja、Clang、LLD 和 uv。源码下载需要网络，已有该提交的 LLVM 源码可直接设为 `SOURCE` 并跳过克隆。通过 `JOBS` 调整并行数。原实验机是配备 AMD Ryzen 7 9700X 的 Ubuntu 虚拟机，分配了 6 vCPU 和 12 GB 内存，计时使用 `taskset -c 0`。

```bash
PACKAGE=$PWD
WORK=$(mktemp -d)
SOURCE=$WORK/llvm-project
BUILD=$WORK/llvm-build
REV=04e0e9cc603537fbc16685f872fba17f937f90ff
JOBS=${JOBS:-2}
BUILD_PYTHON=$(uv run --no-project python -c 'import sys; print(sys.executable)')

git clone --filter=blob:none --no-checkout https://github.com/llvm/llvm-project.git "$SOURCE"
git -C "$SOURCE" checkout --detach "$REV"
git -C "$SOURCE" apply --check "$PACKAGE/patch/indirect-call-promotion-auto.patch"
git -C "$SOURCE" apply "$PACKAGE/patch/indirect-call-promotion-auto.patch"

CC=clang CXX=clang++ cmake -G Ninja -S "$SOURCE/llvm" -B "$BUILD" \
  -DCMAKE_BUILD_TYPE=Release -DLLVM_USE_LINKER=lld \
  -DPython3_EXECUTABLE="$BUILD_PYTHON" -DLLVM_PARALLEL_LINK_JOBS=1 \
  -DLLVM_ENABLE_PROJECTS='bolt;clang;lld' -DLLVM_TARGETS_TO_BUILD='X86;AArch64'
ninja -C "$BUILD" -j "$JOBS" llvm-bolt llvm-objcopy llvm-readelf llvm-objdump llc merge-fdata
ninja -C "$BUILD" -j "$JOBS" check-bolt
"$BUILD/bin/llvm-lit" -v "$BUILD/tools/bolt/test/X86/icp-auto.s"
```

归档的对照回归使用无补丁的 `653f42c5e6ec7d052bda334661a85f844c356e10`，与补丁版存在上游版本差异。[测试记录](validation.md)

## 4. 为重新构建的 objdump 采集 profile

下面按重链、插桩、采集顺序执行。插桩需要带 `.rela.text` 的 x86-64 ELF 和构建树里的 `libbolt_rt_instr.a`。每个输入单独采集五次，合并后用于对应的计时。

```bash
LLVM_BUILD="$BUILD" uv run --no-project python "$PACKAGE/tools/relink_with_relocs.py" bin/llvm-objdump
OBJ=$BUILD/bin/llvm-objdump.reloc
"$BUILD/bin/llvm-readelf" -SW "$OBJ" | grep '\.rela\.text'

BOLT=$BUILD/bin/llvm-bolt
LLC=$BUILD/bin/llc
RUNTIME=$BUILD/lib/libbolt_rt_instr.a
test -s "$RUNTIME"

collect_profile() {
  local input=$2 dir=$WORK/profile-$1
  mkdir "$dir"
  "$BOLT" "$OBJ" --instrument \
    -runtime-instrumentation-lib="$RUNTIME" \
    -instrumentation-file="$dir/prof.fdata" \
    -instrumentation-file-append-pid=true \
    -instrumentation-binpath="$dir/obj.inst" -o "$dir/obj.inst"
  for _ in 1 2 3 4 5; do "$dir/obj.inst" -d "$input" > /dev/null; done
  "$BUILD/bin/merge-fdata" "$dir"/prof.fdata.* > "$dir/merged.fdata"
}

collect_profile self "$OBJ"
collect_profile llc "$LLC"
```

若用新构建重跑计时，第二节的 `BOLT`、`LLVM_OBJCOPY`、`PROG` 和输入分别指向新构建产物，`DATA_FILE` 用对应的 `profile-self` 或 `profile-llc` 下的 `merged.fdata`。新的工具链和 ELF 布局可能影响绝对用时和相对收益。

## 5. 历史筛查

随包保留四个旧候选的逐块记录，可用第一节的分析命令复算。对齐预算和 `cdsplit` 旧候选的重新构建依赖课程实验树里的相应实现。早期筛查与诊断脚本保存了当时的路径和命令。[脚本索引](../tools/README.md)
