# 操作系统 · 2026 年春季

[实验报告](实验/labs/reports/)按 Lab1–5 编排。[实验代码](实验/labs/)保留课程最后阶段的内核、文件系统和构建配置，包含同步、死锁检测、多核调度等实验修改。各阶段的实现差异见报告。

实验基于 [LearningOS rCore-Tutorial-Code](https://github.com/LearningOS/rCore-Tutorial-Code)，保留[框架说明](实验/labs/README.md)和[原许可证](实验/labs/LICENSE)。框架说明中的分支切换操作仅适用于原项目。

如需运行，请在独立工作目录准备 Rust `nightly-2024-05-02`、`riscv64gc-unknown-none-elf` 目标、cargo-binutils 和 QEMU。按课程版本配齐 [用户程序](https://github.com/LearningOS/rCore-Tutorial-Test)到 `实验/labs/user/`，并将匹配的 RustSBI 引导文件放到 `实验/labs/bootloader/rustsbi-qemu.bin`，再进入 `实验/labs/os/` 执行 `make run`。未附带用户测试仓库、引导镜像和构建缓存，未复测完整启动与评分流程。
