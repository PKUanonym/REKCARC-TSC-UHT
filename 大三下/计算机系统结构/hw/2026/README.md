# 计算机系统结构 · 2026 年春季

[书面作业](作业/)收录 HW1–3。第三次作业可直接阅读 Markdown，附带的 TeX 文件通过 `markdown` 宏包读取同目录下的 `HW3.md`，编译时需安装或替换 Hiragino Sans GB 字体。

## 实验

- [Cache](实验/cache/README.md)包含容量、行大小、相联度、矩阵乘法与缓存策略实验。在 `实验/cache` 执行 `make all` 编译，运行示例见该目录的说明。样例测量值与测试机器有关。
- [Tomasulo](实验/tomasulo/reports/lab1.md)包含保留站、访存、指令提交和分支预测等实验修改。进入 `实验/tomasulo`，执行 `cmake -S . -B build` 和 `cmake --build build --target instruction-test checker`。运行完整测试还需 RISC-V 交叉工具链，未复测全部测试程序。

Tomasulo 沿用[课程实验框架](https://lab.cs.tsinghua.edu.cn/ca-lab-docs/labs/tomasulo/)，保留[框架说明](实验/tomasulo/readme.md)和 `thirdparty/cxxopts.hpp` 中的许可声明。框架文档中的年份沿用原版，个人实验完成于 2026 年春季。
