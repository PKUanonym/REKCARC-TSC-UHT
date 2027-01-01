# Tomasulo 模拟器实验报告

## 实现功能

本次实验完成了 Tomasulo 模拟器必做部分，并进一步完成了选做的分支预测功能。必做部分主要实现了后端发射、保留站、提交、Load Buffer 和 Store Buffer 的核心逻辑；选做部分实现了基于 BTB 和两位饱和计数器的分支预测器。

具体功能如下：

1. 实现 `Backend::dispatchInstruction`
   - 在指令进入后端前检查 ROB 和目标保留站是否有空位。
   - 根据 `getFUType` 将指令分发到 ALU、BRU、LSU、MUL、DIV 对应保留站。
   - 对 `EXTRA::EXIT` 这类 `FUType::NONE` 指令，只写入 ROB，不进入保留站。
   - 保证发射失败时无副作用。

2. 实现 `Backend::commitInstruction`
   - 支持普通计算指令、Load、Store、Branch/JAL/JALR 和 EXIT 的提交。
   - 普通写回类指令在 ROB 头部 ready 后写回寄存器堆，并清除对应 busy 状态。
   - Store 指令提交时从 Store Buffer 取出待写数据，按 `SB/SH/SW` 生成 byte enable，完成内存层次写入后再弹出 ROB 和 Store Buffer。
   - Load 指令提交时检查 Load Buffer 项是否被无效化；若被无效化，则跳回该 Load 指令重新执行并刷新后端。
   - 分支预测错误或误取指令时，计算正确跳转目标，通知前端跳转并刷新后端。
   - 提交 `EXTRA::EXIT` 时返回结束信号。

3. 实现保留站逻辑
   - 插入指令时构造 `IssueSlot`，读取两个源操作数。
   - 若源寄存器正在等待 ROB 结果，则记录等待的 ROB 编号；若对应 ROB 已 ready，则直接旁路读取 ROB 结果。
   - 源操作数处理完成后再标记目的寄存器 busy，避免 `rd == rs1/rs2` 时错误依赖自身。
   - 根据 CDB 写回端口唤醒等待同一 ROB 项的保留站表项。
   - 支持已唤醒指令发射，并在发射后压缩保留站，保持内部指令顺序。
   - Store 指令只允许按 Store 之间的程序顺序发射，同时保留 Load 越过未就绪 Store 的能力，以支持乱序 Load 检测。

4. 实现 Store Buffer 和 Load Buffer
   - `StoreBuffer::query` 按 ROB 环形顺序查询当前指令之前的 Store，命中相同 word 地址时返回最新值，实现 store-to-load forwarding。
   - `LoadBuffer::check` 在 Store 执行时查找顺序在该 Store 之后、已经推测执行且访问同一 word 地址的 Load，并将其标记为 invalid。

5. 实现选做分支预测
   - 在 `FrontendWithPredict` 中实现直接映射 BTB，BTB 项记录 `pc`、跳转目标、两位饱和计数器、valid 位，以及该项是否对应条件分支。
   - 对 branch 指令使用标准两位饱和计数器：计数器为 0 或 1 时预测不跳转，计数器为 2 或 3 时预测跳转。
   - 对 JAL/JALR 这类无条件控制流指令，在 BTB 命中时直接预测跳转到记录的目标地址。
   - 实现 `bpuFrontendUpdate`，向指令携带 `BranchPredictBundle`，记录预测是否跳转以及预测目标。
   - 实现 `calculateNextPC`，根据 BTB 查询结果决定下一周期 PC。
   - 实现 `bpuBackendUpdate`，在控制流指令提交时更新 BTB 和两位饱和计数器。
   - 本次选做未实现 RAS，保留文档中 RAS 作为进一步优化方向。

## 实现思路

整体实现遵循 Tomasulo 算法中「乱序执行、顺序提交」的原则。ROB 维护程序顺序，保留站负责等待操作数和发射，CDB 写回结果并唤醒依赖项，最终所有可见状态只在 ROB 头部提交时更新。

在发射阶段，首先检查 ROB 是否可插入，再检查指令对应的保留站是否有空位。这样可以保证函数返回 `false` 时不会修改 ROB、保留站或寄存器 busy 状态。指令成功进入 ROB 后，普通指令进入对应保留站，保留站根据寄存器 busy 状态决定源操作数是立即可用、需要等待 ROB，还是可以从已经 ready 的 ROB 项旁路读取。

在保留站中，`IssueSlot` 保存指令、ROB 编号和两个读端口。每个读端口包含是否等待唤醒、等待的 ROB 编号以及当前值。执行单元完成后会通过 `ROBStatusWritePort` 写回，保留站遍历所有 busy slot，将等待同一 ROB 编号的读端口置为 ready 并写入结果。发射时选择已经唤醒的 slot，并压缩数组以保持插入顺序。

提交阶段严格以 ROB 头部为准。普通写回类指令写寄存器；Load 先检查 Load Buffer 是否失效；Store 先等待内存写入真正完成，再弹出 Store Buffer 和 ROB。若提交时发现分支预测错误，或者 Load 被 Store 检测为顺序错误，则通过前端跳转接口修正 PC，并调用后端 flush 清空错误路径上的状态。

Load/Store 相关逻辑使用 ROB 编号和 ROB pop 指针计算环形队列中的相对顺序。Store Buffer 查询只考虑当前指令之前的 Store，并返回同地址的最新 Store 数据。Load Buffer 检查只无效化程序顺序位于当前 Store 之后且已经执行过的 Load，从而保证内存相关冒险可以通过重新执行 Load 修正。

选做分支预测部分采用「前端预测，后端提交更新」的方式实现。前端取指时，`calculateNextPC` 查询 BTB：如果当前 PC 命中 BTB，并且该项为无条件跳转，或者条件分支计数器处于预测跳转状态，则下一条 PC 设置为 BTB 中的目标地址；否则顺序取 `pc + 4`。为了保证取指时用于选择 next PC 的预测结果与随后写入 Instruction 的 `predictBundle` 一致，我在 `FrontendWithPredict` 中加入了一个预测快照缓存，使 `bpuFrontendUpdate` 能复用同一次取指计算出的预测结果。

后端提交控制流指令时生成 `BpuUpdateData` 并调用 `frontend.bpuBackendUpdate`。对于条件分支，根据实际是否跳转递增或递减两位饱和计数器，并记录实际跳转目标；对于 JAL/JALR，直接将计数器置为强跳转并记录目标地址。预测错误仍由后端提交逻辑负责检测和 flush，BPU 更新放在 flush 之前完成，因此重新取指时能够使用刚学习到的预测信息。

## 测试与验证

选做部分的得分条件是：必做功能中通过的测试，在开启分支预测后也必须全部通过，并且分支预测 CPU 的运行周期数要小于未实现分支预测的 CPU。`checker -p` 会在同一个测例上先运行 `ProcessorWithPredict`，再运行普通 `Processor`，并检查预测版本是否更快，因此我用它作为选做部分的主要验证方式。

完成实现后运行了如下构建和测试：

```bash
cmake --build build --target checker -j4
cd build && ./checker -f ./test/selection_sort -c ../checkfiles/selection_sort.chk
cd build && ./checker -f ./test/ntt -c ../checkfiles/ntt.chk
cd build && ./checker -p -f ./test/selection_sort -c ../checkfiles/selection_sort.chk
cd build && ./checker -p -f ./test/ntt -c ../checkfiles/ntt.chk
```

必做回归测试中，`selection_sort` 和 `ntt` 均通过检查点。对这些本地有 checkfile 且必做中已经通过的测例，开启分支预测后也全部通过正确性检查，并且 `checker -p` 的周期比较均通过：

- `selection_sort`：无预测 2226 cycles，开启预测后 1477 cycles。
- `ntt`：无预测 20294 cycles，开启预测后 16907 cycles。

## Git Commit Hash

实现代码对应的最终提交为：

```text
41d2741b61948f39c6597fade264409099acbdfe
```

提交信息：

```text
feat(predict): add BTB branch prediction
```
