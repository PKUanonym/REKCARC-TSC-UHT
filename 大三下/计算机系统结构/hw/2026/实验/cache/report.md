# 缓存测量实验报告

## 实验环境

- 机器：MacBook Pro
- 芯片：Apple M5
- 架构：arm64e
- 核心数：10
- 内存：16 GB
- 编译器：Apple clang 21.0.0
- `hw.cachelinesize`：128 B
- `hw.l1icachesize`：128 KiB
- `hw.l1dcachesize`：64 KiB
- `hw.l2cachesize`：6 MiB

说明：这是苹果 M 芯片平台，和文档示例中的 x86 主流 CPU 不同，因此以下结论以本机实测为主。

## 实验代码

- `src/step1_cache_size.cpp`
- `src/step2_cache_line.cpp`
- `src/step3_associativity.cpp`
- `src/step4_matrix.cpp`
- `src/step4_matrix_template.cpp`
- `src/optional_policy.cpp`

编译：

```bash
make all
```

样例运行并生成结果：

```bash
make run-sample
```

## 步骤 1：Cache Size

### 访存序列

使用 pointer chasing 的顺序访问。工作集从 1 KB 逐步翻倍到 8 MB，步长固定为 64 B。

### 测量结果

结果见 `results/step1_cache_size.csv`。

### 分析

在工作集较小时，访问时间较平稳；当工作集增大到约 512 KB 左右后，平均访问时间开始上升，说明已经逐渐超过某一级 Cache 容量。

### 思考题

L1 DCache 和 L2 Cache 的测量方法本质相同，但更高层级往往更容易受到预取、共享缓存、系统噪声和访问模式影响，因此转折点可能不如 L1 那样清晰。本次在 Apple M5 上也观察到这种“高层级更模糊”的现象。

## 步骤 2：Cache Line Size

### 访存序列

固定数组大小为 8 MB，改变步长从 4 B 到 4096 B，循环扫描整个数组。

### 测量结果

结果见 `results/step2_cache_line.csv`。

### 分析

在 64 B 之后访问代价明显上升，128 B 之后进一步稳定增大。系统查询得到 `hw.cachelinesize = 128`，与 128 B 后访问代价基本进入高位区间相符。64 B 附近的提前上升可能来自预取、访问粒度以及 Apple M 平台的缓存层次行为。

### 思考题

Prefetch 会影响该实验结果。顺序或近顺序访问越明显，预取器越容易提前把后续 Cache Line 拉入缓存，因此曲线的拐点会被“抹平”或提前出现。本实验通过固定大数组和多次重复，尽量减小了偶然性，但不能完全消除预取影响。

## 步骤 3：Cache Associativity

### 访存序列

构造同一缓存集合上的冲突访问链，逐步增加冲突的行数。

### 测量结果

结果见 `results/step3_associativity.csv`。

### 分析

当冲突行数从 8 增加到 9 时，访问时间出现明显跃升，因此可推断该层 Cache 的相联度大约为 8。

### 相联度算法分析

使用的方法是“固定集合冲突 + 逐步增加冲突块数”。理论上，当访问块数不超过相联度时，后续访问仍可命中；一旦超过相联度，替换开始频繁发生，平均访问时间会显著增加。相比单纯看总容量，这个方法直接放大了 set 冲突，因此对相联度更敏感。

## 步骤 4：矩阵乘法优化

### 优化思路

- 将 `B` 预转置，减少内层访问的跨行跳转
- 使用分块乘法，提高局部性
- 内层 `k` 维做小范围展开，降低循环开销

### 约束处理

`step4_matrix_template.cpp` 单独使用 `-O0` 编译，保留实验文档原模板结构，仅替换 TODO 区域中的优化逻辑。`step4_matrix.cpp` 是额外提供的可参数化测试版。

### 测量结果

结果见 `results/step4_matrix.csv`。

### 分析

在本机上，模板版朴素程序约为 1.79 s，优化版本约为 0.56 s，加速比约 3.17 倍，满足 3 倍加速要求。参数化版本的样例结果也保存在 `results/step4_matrix.csv` 中。

## 选做部分

### 替换策略

构造了两类冲突访问序列：

- 常规冲突扫描：通过增加冲突行数，观察访问时间突变点
- LRU/FIFO 区分序列：按 `A0, A1, ..., A{w-1}, A0, A{w}, target` 访问

理论上，LRU 和 FIFO 对 `target` 的命中/失效判断不同，可用于区分策略。结果输出见 `results/optional_policy.csv` 和长样本 `results/optional_policy_long.csv`。

在本机样本中，冲突阈值稳定出现在 8 和 9 之间，说明冲突替换现象稳定存在。LRU/FIFO 对照序列中，`target0_after_refresh` 略快于 `target1_after_refresh`，方向上更接近 LRU 预期；但差异不够大，说明 Apple M5 的真实策略可能不是严格 LRU/FIFO，而是近似策略或带额外随机化/预取影响。

### 写策略

通过比较 read-only、write-only、read-modify-write，以及带内存屏障的 write-hit / write-miss-like 延迟，观察写路径是否明显更慢。结果见 `results/optional_policy_long.csv`。

本机长样本中，普通 write-only 与 read-only 延迟接近；加入屏障后，write-hit-barrier 约 4.34 ns，write-miss-like-barrier 约 5.72 ns。写命中仍明显快于近似写缺失，说明 L1 DCache 写命中不会像严格 write-through 那样每次都表现为等待下一级存储写入完成。因此本实验判断：本机 L1 DCache 未表现为严格 Write-through，更符合 Write-back 或带 store buffer 的写回式行为。

## 机器 Cache 参数

通过 `sysctl` 读取到的参数如下：

| 参数 | 数值 |
| --- | --- |
| Cache Line Size | 128 B |
| L1 ICache | 128 KiB |
| L1 DCache | 64 KiB |
| L2 Cache | 6 MiB |
| physicalcpu | 10 |
| logicalcpu | 10 |

实测结果中，步骤 3 的冲突访问在 8 到 9 条之间出现跳变，与以 64 KiB L1 DCache 为基准构造冲突序列的预期一致。

## 结果文件

- `results/step1_cache_size.csv`
- `results/step2_cache_line.csv`
- `results/step3_associativity.csv`
- `results/step4_matrix.csv`
- `results/step4_matrix_template.txt`
- `results/optional_policy.csv`
- `results/optional_policy_long.csv`
