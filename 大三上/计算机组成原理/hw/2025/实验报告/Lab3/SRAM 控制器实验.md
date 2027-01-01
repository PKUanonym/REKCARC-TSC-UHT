# 实验 3：SRAM 控制器实验

## 实验目的

1. 熟悉 ThinPAD-Cloud 教学计算机内存储器的配置及与总线的连接方式；
2. 掌握教学机内存（SRAM）的访问时序和方法；
3. 理解总线数据传输的基本原理。

## 实验环境

Windows 11 64 位系统，使用 Vivado 2024.2 进行开发。

## 实验内容

使用教学计算机上的 FPGA 芯片，设计一个 Wishbone 协议的 SRAM 控制器，完成对存储器 SRAM 的访问。

## SRAM 状态机设计

### 状态定义

本实验采用有限状态机（FSM）来控制 SRAM 的读写操作，状态定义如下：

```systemverilog
typedef enum logic [2:0] {
    STATE_IDLE,       // 空闲状态：等待 Wishbone 总线请求，所有 SRAM 控制信号无效
    STATE_READ,       // 读操作第 1 周期：设置 SRAM 读信号，等待 SRAM 数据准备
    STATE_READ_2,     // 读操作第 2 周期：SRAM 数据已准备好，读取数据并发送 ACK
    STATE_WRITE,      // 写操作第 1 周期：设置 SRAM 地址和字节使能，准备写入
    STATE_WRITE_2,    // 写操作第 2 周期：设置写使能和数据，执行实际写入
    STATE_WRITE_3,    // 写操作第 3 周期：完成写入，发送 ACK 信号
    STATE_DONE        // 完成状态：操作完成，准备返回空闲状态
} state_t;
```

### 状态功能详解

#### STATE_IDLE（空闲状态）
- **功能**：等待 Wishbone 总线请求，所有 SRAM 控制信号处于无效状态
- **SRAM 信号**：
  - `ce_n = 1`：片选无效
  - `oe_n = 1`：输出使能无效
  - `we_n = 1`：写使能无效
  - `be_n = 1111`：所有字节使能无效
- **状态转换**：
  - 检测到读请求（`wb_cyc_i & wb_stb_i & !wb_we_i`）→ `STATE_READ`
  - 检测到写请求（`wb_cyc_i & wb_stb_i & wb_we_i`）→ `STATE_WRITE`
  - 无请求 → 保持 `STATE_IDLE`

#### STATE_READ（读操作第 1 周期）
- **功能**：设置 SRAM 读信号，等待 SRAM 数据准备
- **SRAM 信号**：
  - `ce_n = 0`：片选有效，激活 SRAM
  - `oe_n = 0`：输出使能有效，SRAM 开始输出数据
  - `we_n = 1`：写使能无效，确保是读操作
  - `be_n = ~wb_sel_i`：根据 Wishbone 选择信号设置字节使能
- **状态转换**：`STATE_READ` → `STATE_READ_2`

#### STATE_READ_2（读操作第 2 周期）
- **功能**：SRAM 数据已稳定，读取数据并发送 ACK 信号
- **SRAM 信号**：与 `STATE_READ` 相同，保持读信号稳定
- **Wishbone 信号**：
  - `wb_ack_o = 1`：发送 ACK 信号表示读操作完成
  - `wb_dat_o = sram_data`：将 SRAM 数据输出到 Wishbone 总线
- **状态转换**：`STATE_READ_2` → `STATE_DONE`

#### STATE_WRITE（写操作第 1 周期）
- **功能**：设置 SRAM 地址和字节使能，准备写入环境
- **SRAM 信号**：
  - `ce_n = 0`：片选有效
  - `oe_n = 1`：输出使能无效，SRAM 不输出数据
  - `we_n = 1`：写使能无效，还未开始写入
  - `be_n = ~wb_sel_i`：设置字节使能
- **状态转换**：`STATE_WRITE` → `STATE_WRITE_2`

#### STATE_WRITE_2（写操作第 2 周期）
- **功能**：执行实际的数据写入，数据从 FPGA 输出到 SRAM
- **SRAM 信号**：
  - `ce_n = 0`：片选有效
  - `oe_n = 1`：输出使能无效，SRAM 不输出数据
  - `we_n = 0`：写使能有效，开始写入数据
  - `be_n = ~wb_sel_i`：保持字节使能
- **内部信号**：
  - `sram_data_oe = 1`：使能数据输出到 SRAM
  - `sram_data_out = wb_dat_i`：将 Wishbone 数据写入 SRAM
- **状态转换**：`STATE_WRITE_2` → `STATE_WRITE_3`

#### STATE_WRITE_3（写操作第 3 周期）
- **功能**：完成写入操作，撤销写使能并发送 ACK 信号
- **SRAM信号**：
  - `ce_n = 0`：片选有效
  - `oe_n = 1`：输出使能无效
  - `we_n = 1`：写使能无效，写入完成
  - `be_n = ~wb_sel_i`：保持字节使能
- **Wishbone 信号**：
  - `wb_ack_o = 1`：发送 ACK 信号表示写操作完成
- **状态转换**：`STATE_WRITE_3` → `STATE_DONE`

#### STATE_DONE（完成状态）
- **功能**：操作完成，准备返回空闲状态
- **SRAM信号**：保持 SRAM 激活状态
- **状态转换**：`STATE_DONE` → `STATE_IDLE`

## 仿真模拟

### 仿真环境配置

在 `lab3_tb.sv` 文件中，我们设置了随机数种子为 2048，以确保测试结果的可重现性：

```systemverilog
module lab3_tb;
  ...
  initial begin
    dip_sw = 32'h2048;
    ...
  end
  ...
endmodule
```

实验采用了系统性的测试策略，通过 `sram_tester` 模块实现了全面的 SRAM 访问验证。

### 仿真波形分析

在 Vivado 中运行仿真后，我们获得了详细的时序波形图，节选片段如下图所示：

<img src="./Assets/simulation.png" style="zoom:67%;" />

从波形图中可以清晰地观察到一次完整的 BaseRAM 写操作时序：

- **第 1 周期**：设置地址和字节使能信号，准备写入环境
- **第 2 周期**：激活写使能信号，数据从 Wishbone 总线传输到 SRAM
- **第 3 周期**：撤销写使能，完成写入操作并发送 ACK 信号

整个写入过程严格遵循 SRAM 芯片的时序要求，确保了数据写入的可靠性。

### 硬件平台验证

为了验证设计的正确性，我们在 ThinPAD-Cloud 云平台上进行了实际硬件测试。使用相同的随机种子（2048）进行测试，并通过云平台工具记录前 20 次读写操作：

<img src="./Assets/onlineboard.png" style="zoom: 67%;" />

硬件测试结果如下图所示：

<img src="./Assets/baseram.png" style="zoom: 67%;" />

通过对比仿真结果与硬件测试结果，我们验证了 SRAM 状态机设计的正确性。

## 思考题

> 静态存储器的读和写各有什么特点？

**读操作特点：**

1. 读取操作不会改变存储单元中的数据内容，数据在读取后依然保持原值；
3. 在本实验中，读操作需要 2 个时钟周期完成（STATE_READ → STATE_READ_2）；
4. 读操作时数据总线处于输入状态，由 SRAM 芯片驱动数据线。

**写操作特点：**

1. 写入操作会完全覆盖目标地址的原有数据；
3. 在本实验中，写操作需要 3 个时钟周期完成（STATE_WRITE → STATE_WRITE_2 → STATE_WRITE_3）；
4. 写操作时数据总线处于输出状态，由 SRAM 控制器驱动数据线。

从实验代码可以看出，读操作相对简单，而写操作需要更精细的时序控制，这体现了 SRAM 芯片对写操作的严格时序要求。

> 什么是 RAM 芯片输出的高阻态？它的作用是什么？

高阻态是指数字电路输出端呈现高阻抗状态，既不是逻辑高电平（1），也不是逻辑低电平（0），而是处于“悬空”状态。

**高阻态在 SRAM 中的作用：**

1. 当 SRAM 芯片不参与数据传输时，其数据线输出高阻态，避免与其他设备产生总线冲突；
2. 另一方面，我们通过三态门实现数据总线的双向传输，当芯片未被选中时便自动进入高阻态。

**实验中的实现：**

在 `sram_controller.sv` 中，我们通过以下代码实现三态门控制：

```systemverilog
// 三态门控制
assign sram_data = sram_data_oe ? sram_data_out : {SRAM_DATA_WIDTH{1'bz}};
```

当 `sram_data_oe = 0` 时，数据线输出高阻态（1'bz），允许其他设备使用总线；当 `sram_data_oe = 1` 时，控制器驱动数据线输出。

> 本实验完成的是将 BaseRAM 和 ExtRAM 作为独立的存储器单独进行访问的功能。如果希望将 Base_RAM 和 Ext_RAM 作为一个统一的 64 位数据的存储器进行访问，该如何进行？

从 `lab3_top.sv` 可以看出，当前系统使用 `wb_mux_2` 将两个 32 位 SRAM 控制器分别映射到不同的地址空间。

如果希望将 Base_RAM 和 Ext_RAM 作为一个统一的 64 位数据的存储器进行访问，我们可以将两个 32 位 SRAM 的地址空间合并为一个连续的 64 位地址空间，其中低 32 位数据存储在 BaseRAM，高 32 位数据则存储在 ExtRAM 中。SRAM 的读写操作相应修改如下：

- 读操作：同时从两个 SRAM 读取数据，组合成 64 位数据；
- 写操作：将 64 位数据分解为两个 32 位数据，同时写入两个 SRAM 中。

为此，我们需要特别处理两个 SRAM 的时序同步问题，并扩展 Wishbone 接口以适配 64 位数据传输。
