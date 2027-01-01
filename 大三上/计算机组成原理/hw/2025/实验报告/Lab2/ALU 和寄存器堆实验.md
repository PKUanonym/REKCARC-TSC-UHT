# 实验 2：ALU 和寄存器堆实验

## 实验目的

1. 了解 ALU 各类计算、寄存器堆逻辑的实现方式；
2. 借助状态机代码模板，体会 SystemVerilog 中有限状态机的设计方法；
3. 进一步熟悉模块化的硬件设计思路，学习仿真调试方法。

## 实验环境

Windows 11 64 位系统，使用 Vivado 2024.2 进行开发。

## 实验内容

算术逻辑部件 ALU 是处理器中完成算术、逻辑运算的模块，而寄存器堆 RF 是一组寄存器的集合，用于在内存与运算部件之间暂存数据。在本次实验中，我们将实现完整的 ALU 和寄存器堆模块，并通过一个控制状态机对二者进行控制，成为一个可以执行简单运算指令，并可以输入、输出数据的计算器。

## 仿真波形

为了测试全部十种操作的实现的正确性，我们在 `thinpad_top.srcs/sim_1/new/tb/lab2_tb.sv` 中的自定义测试输入序列部分编写如下的测试脚本，并进行仿真调试。

```systemverilog
module lab2_tb;
  ......
  initial begin
    // 在这里可以自定义测试输入序列，例如：
    dip_sw = 32'h0;
    touch_btn = 0;
    reset_btn = 0;
    push_btn = 0;

    #100;
    reset_btn = 1;
    #100;
    reset_btn = 0;
    #1000;      // 等待复位结束

    // 样例：使用 POKE 指令为寄存器赋随机初值
    for (int i = 1; i < 32; i = i + 1) begin
      #100;
      rd = i;   // only lower 5 bits
      dip_sw = `inst_poke(rd, $urandom_range(0, 65536));
      push_btn = 1;

      #100;
      push_btn = 0;

      #1000;
    end

    // ========== 测试所有 ALU 操作 ==========
    $display("========== 开始测试 ALU 操作 ==========");

    // 测试 1: ADD (加法) - R3 = R1 + R2
    $display("[测试] ADD: R3 = R1 + R2");
    rs1 = 5'd1;
    rs2 = 5'd2;
    rd = 5'd3;
    dip_sw = `inst_rtype(rd, rs1, rs2, ADD);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    // 使用 PEEK 验证结果
    dip_sw = `inst_peek(5'd3, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R3 = 0x%04h (LED 显示)", leds);

    // 测试 2: SUB (减法) - R4 = R1 - R2
    $display("[测试] SUB: R4 = R1 - R2");
    rs1 = 5'd1;
    rs2 = 5'd2;
    rd = 5'd4;
    dip_sw = `inst_rtype(rd, rs1, rs2, SUB);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd4, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R4 = 0x%04h (LED 显示)", leds);

    // 测试 3: AND (逻辑与) - R5 = R1 & R2
    $display("[测试] AND: R5 = R1 & R2");
    rs1 = 5'd1;
    rs2 = 5'd2;
    rd = 5'd5;
    dip_sw = `inst_rtype(rd, rs1, rs2, AND);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd5, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R5 = 0x%04h (LED 显示)", leds);

    // 测试 4: OR (逻辑或) - R6 = R1 | R2
    $display("[测试] OR: R6 = R1 | R2");
    rs1 = 5'd1;
    rs2 = 5'd2;
    rd = 5'd6;
    dip_sw = `inst_rtype(rd, rs1, rs2, OR);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd6, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R6 = 0x%04h (LED 显示)", leds);

    // 测试 5: XOR (逻辑异或) - R7 = R1 ^ R2
    $display("[测试] XOR: R7 = R1 ^ R2");
    rs1 = 5'd1;
    rs2 = 5'd2;
    rd = 5'd7;
    dip_sw = `inst_rtype(rd, rs1, rs2, XOR);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd7, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R7 = 0x%04h (LED 显示)", leds);

    // 测试 6: NOT (逻辑非) - R8 = ~R1
    $display("[测试] NOT: R8 = ~R1");
    rs1 = 5'd1;
    rs2 = 5'd0;   // NOT 只使用 rs1
    rd = 5'd8;
    dip_sw = `inst_rtype(rd, rs1, rs2, NOT);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd8, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R8 = 0x%04h (LED 显示)", leds);

    // 准备测试移位操作：装载特定值
    $display("[准备] 为移位测试装载特定值");
    dip_sw = `inst_poke(5'd10, 16'hA5A5);  // R10 = 0xA5A5
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_poke(5'd11, 16'd4);      // R11 = 4 (移位量)
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    // 测试 7: SLL (逻辑左移) - R12 = R10 << R11
    $display("[测试] SLL: R12 = R10 << 4");
    rs1 = 5'd10;
    rs2 = 5'd11;
    rd = 5'd12;
    dip_sw = `inst_rtype(rd, rs1, rs2, SLL);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd12, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R12 = 0x%04h (LED 显示, 期望 0x5A50)", leds);

    // 测试 8: SRL (逻辑右移) - R13 = R10 >> R11
    $display("[测试] SRL: R13 = R10 >> 4");
    rs1 = 5'd10;
    rs2 = 5'd11;
    rd = 5'd13;
    dip_sw = `inst_rtype(rd, rs1, rs2, SRL);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd13, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R13 = 0x%04h (LED 显示, 期望 0x0A5A)", leds);

    // 准备测试算术右移：装载负数
    dip_sw = `inst_poke(5'd14, 16'hF000);  // R14 = 0xF000 (负数)
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    // 测试 9: SRA (算术右移) - R15 = R14 >>> R11 (保留符号位)
    $display("[测试] SRA: R15 = R14 >>> 4");
    rs1 = 5'd14;
    rs2 = 5'd11;
    rd = 5'd15;
    dip_sw = `inst_rtype(rd, rs1, rs2, SRA);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd15, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R15 = 0x%04h (LED 显示, 期望 0xFF00)", leds);

    // 测试 10: ROL (循环左移) - R16 = ROL(R10, R11)
    $display("[测试] ROL: R16 = ROL(R10, 4)");
    rs1 = 5'd10;
    rs2 = 5'd11;
    rd = 5'd16;
    dip_sw = `inst_rtype(rd, rs1, rs2, ROL);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;

    dip_sw = `inst_peek(5'd16, 16'd0);
    push_btn = 1;
    #100;
    push_btn = 0;
    #2000;
    $display("  R16 = 0x%04h (LED 显示, 期望 0x5A5A)", leds);

    $display("========== ALU测试完成 ==========");

    #10000 $finish;
  end
  ......
endmodule
```

仿真过程中的一段波形如下所示。

<img src="./Assets/image-20251009205013847.png" alt="image-20251009205013847" style="zoom: 67%;" />

## 云上实验

首先我们通过 POKE 指令将立即数 16'b0000000000001111 写入 1 号寄存器当中。

<img src="./Assets/image-20251009202901481.png" alt="image-20251009202901481" style="zoom:50%;" />

在这之后，可以通过 PEEK 指令查询其值，如下所示。

<img src="./Assets/image-20251009202933403.png" alt="image-20251009202933403" style="zoom:50%;" />

然后同样通过 POKE 指令将立即数 16'b0000111100000000 写入 2 号寄存器中。

<img src="./Assets/image-20251009203043722.png" alt="image-20251009203043722" style="zoom:50%;" />

同样也可通过 PEEK 指令查询其值，如下图所示。

<img src="./Assets/image-20251009203120338.png" alt="image-20251009203120338" style="zoom:50%;" />

然后运行 ADD 指令将 1 号寄存器和 2 号寄存器的数值之和存至 3 号寄存器中。

<img src="./Assets/image-20251009203344891.png" alt="image-20251009203344891" style="zoom:50%;" />

在这之后，我们可以通过 PEEK 指令查询其值。

<img src="./Assets/image-20251009203522505.png" alt="image-20251009203522505" style="zoom:50%;" />

## 思考题

> 假设需要你的 ALU 支持乘法和除法运算，而这些运算均不能在一个周期内完成，应该如何改动你的状态机？给出新的状态转移图，并做简要说明。

当前的ALU设计中，所有运算都在单个时钟周期内完成（CALC 状态）。如果要支持乘法和除法这样的多周期运算，需要：

1. **区分单周期和多周期运算**：需要知道当前运算是否需要多个周期
2. **计数运算周期**：需要一个计数器来跟踪多周期运算的进度
3. **保持运算状态**：在运算完成前需要保持在计算状态
4. **检测运算完成**：需要知道何时运算完成，才能进入下一状态

可能需要新增状态定义，示例如下：

```systemverilog
typedef enum logic [2:0] {
  INIT      = 3'b000,     // 初始状态，等待按键
  DECODE    = 3'b001,     // 解析指令
  CALC      = 3'b010,     // 单周期计算（ADD、SUB、AND、OR 等）
  CALC_MULT = 3'b011,     // 多周期计算（乘法、除法）
  WRITE_REG = 3'b100,     // 写寄存器
  READ_REG  = 3'b101      // 读寄存器显示
} state_t;
```

同时新增与之对应的信号定义：

```systemverilog
// 多周期运算控制信号
logic is_multi_cycle;           // 标志当前运算是否为多周期运算
logic alu_busy;                 // ALU 忙标志，由 ALU 模块输出
logic alu_done;                 // ALU 完成标志，由 ALU 模块输出
logic [4:0] cycle_counter;      // 周期计数器（可选，用于简单实现）

// 判断是否为多周期运算
assign is_multi_cycle = (alu_op == 4'b1011) || (alu_op == 4'b1100);     // 乘法和除法
```

如此一来，一种可能的新状态转移图如下所示：

```tex
                    ┌─────────┐
                    │  INIT   │◄────────────────┐
                    └────┬────┘                 │
                         │ push_btn_edge        │
                         ▼                      │
                    ┌─────────┐                 │
              ┌─────┤ DECODE  │                 │
              │     └────┬────┘                 │
              │          │                      │
      is_peek │          │ is_rtype             │
              │          ▼                      │
              │     ┌────────────┐              │
              │  ┌──┤ is_multi?  │──┐           │
              │  │  └────────────┘  │           │
              │  │                  │           │
              │  │ N (单周期)    Y (多周期)       │
              │  │                  │           │
              │  ▼                  ▼           │
              │ ┌────────┐   ┌───────────┐      │
              │ │  CALC  │   │ CALC_MULT │      │
              │ └───┬────┘   └─────┬─────┘      │
              │     │              │ alu_done=0 │
              │     │              │  (循环等待) │
              │     │              │◄───────────┘
              │     │              │ alu_done=1
              │     │              │
              │     ▼              ▼
              │ ┌──────────────────────┐
              │ │     WRITE_REG        │
              │ └──────────────────────┘
              │
              │
              ▼
         ┌──────────┐
         │ READ_REG │
         └──────────┘
```
