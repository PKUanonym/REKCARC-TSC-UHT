# 计算机组成原理 · 2025 年秋季

[书面作业](书面作业/)收录 HW2 和 HW4。[实验报告](实验报告/)按 Lab1–5 编排，依次涉及汇编与监控程序、ALU 和寄存器堆、SRAM 控制器、内存串口和处理器设计。

[汇编代码](实验/rv-2025/asmcode/)包含 ASCII 输出、斐波那契数列与求和示例。在装有 `riscv64-unknown-elf-gcc`、`objcopy` 对应交叉工具和 `hexdump` 的 Linux 环境下，进入该目录执行 `make -f Makefile.linux` 生成内存文件。

硬件实验的实现片段和仿真结果见报告。实验使用 [ThinPAD 工程](https://github.com/thu-cs-lab/thinpad_top)和 [RISC-V 监控程序](https://github.com/thu-cs-lab/supervisor-rv)。完整工程、工具链和镜像需另行准备，未复测 Vivado 仿真或上板流程。
