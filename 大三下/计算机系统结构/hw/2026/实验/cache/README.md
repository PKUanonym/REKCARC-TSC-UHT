# Cache Lab

本目录包含缓存测量实验的 C++ 源码、样例结果和 Markdown 实验报告。

## 文件结构

- `src/common.hpp`：公共计时与工具函数
- `src/step1_cache_size.cpp`：测量 Cache Size
- `src/step2_cache_line.cpp`：测量 Cache Line Size
- `src/step3_associativity.cpp`：测量 Cache 相联度
- `src/step4_matrix.cpp`：可参数化矩阵乘法优化测试
- `src/step4_matrix_template.cpp`：贴近实验文档原模板的矩阵乘法优化提交版
- `src/optional_policy.cpp`：替换策略和写策略验证
- `report.md`：实验报告
- `results/`：样例运行结果

## 编译

```bash
make all
```

其中 `step4_matrix` 会按实验要求使用 `-O0` 编译，其余测量程序默认使用 `-O2`。

## 运行

生成一组样例结果：

```bash
make run-sample
```

也可以单独运行：

```bash
bin/step1_cache_size --max 64M --accesses 64M
bin/step2_cache_line --size 16M --accesses 64M
bin/step3_associativity --cache 64K --line 128 --max-ways 32
bin/step4_matrix --n 512 --block 32
bin/step4_matrix_template
bin/optional_policy --cache 64K --line 128 --ways 8
```
