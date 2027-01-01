# 图像补全实验报告

## 实验内容

本实验基于 Jittor 框架，自行实现了 [Scene Completion Using Millions of Photographs](http://graphics.cs.cmu.edu/projects/scene-completion/) 经典算法。

具体来说，本实验旨在实现一个图像补全系统，通过在图像数据库（Patch 图像）中寻找最匹配的区域，填充待补全图像中的缺失部分（Mask 区域）。

## 算法设计

图像补全的整体流程如下：

### Mask 处理与区域提取

*   对输入的 Mask 图像进行二值化处理。
*   通过腐蚀操作确定待填充的核心区域。
*   计算包含待补全区域的最小外接矩形，以缩小计算范围，提高效率。

### 基于卷积加速的 Patch 匹配

*   将待补全区域作为卷积核，在 Patch 图像中进行滑动窗口搜索。
*   计算 L2 距离最小的匹配块，将匹配问题转化为卷积操作进行加速。

### 基于 GraphCut 的缝隙寻找

*   在匹配块和原图的重叠区域构建流网络。
*   边权由像素梯度的差异决定，使得剪裁缝隙趋向于梯度变化较小或两者梯度接近的地方。
*   使用 Edmonds-Karp 算法求解最大流，通过最小剪裁确定最终的拼接边界。

### 基于 Jacobi 迭代的泊松融合

*   为消除拼接边界处的视觉不连续性，构建泊松方程。
*   手动构建稀疏矩阵系统，通过 Jacobi 迭代法求解线性方程组，实现色彩的平滑过渡。

## 进阶算法实现

### Jittor 卷积加速位置匹配

在寻找最佳匹配块时，传统的双重循环计算 L2 距离效率极低。本项目利用 **Jittor** 框架的卷积算子 `nn.conv2d` 实现了匹配加速。

**实现细节如下**：

*   利用卷积计算互相关项。
*   利用卷积计算 Patch 图像各个位置的平方和项。
*   通过 Jittor 的 GPU 加速特性，大幅缩短了在大尺寸 Patch 图像中搜索的时间。

```python
# image_completion.py 中的卷积加速代码片段
patch_tensor = jt.array([patch_image]).transpose(0,3,1,2).astype(np.int64)
cropped_tensor = jt.array([cropped_input]).transpose(0,3,1,2).astype(np.int64)
# 计算互相关项
correlation_result = nn.conv2d(patch_tensor, cropped_tensor, padding=0, stride=1)

# 计算平方项
patch_squared = patch_tensor * patch_tensor
squared_conv_result = nn.conv2d(patch_squared, window_tensor, padding=0, stride=1)
```

### 自主实现 GraphCut 算法

本项目没有调用第三方库，而是从零开始构建了流网络并实现了最大流算法。

**建图逻辑**：

* 每个像素作为一个节点，相邻像素间建立边。

* 边权计算考虑了图像梯度的相似度，公式如下：
  $$
  M(p, q) = ||I_{patch}(p) - I_{original}(p)|| + ||I_{patch}(q) - I_{original}(q)||.
  $$

*   边界节点连接到源点或汇点，并赋予无限大容量以强制约束。

**求解算法**：

*   实现了 **Edmonds-Karp** 算法，利用 BFS 寻找增广路径并不断更新残留网络。

```python
# network_flow.py 中的最大流实现
def compute_maximum_flow(self, source_vertex, sink_vertex):
    total_flow = 0
    while True:
        # BFS 寻找增广路径
        # ...
        if self.parent_edges[sink_vertex] == -1:
            break
        # 更新流量
        # ...
    return total_flow
```

### 自主实现泊松融合与稀疏矩阵迭代求解

泊松融合通过求解拉普拉斯方程，使补全区域的梯度场尽可能接近 Patch 图像，同时边界值与原图对齐。

**矩阵构建**：

*   手动构建了稀疏矩阵 $A$，其中对角线元素为 4，相邻像素对应元素为 -1。
*   针对边界像素，根据 Dirichlet 边界条件调整矩阵和右端项 $b$。

**稀疏求解器**：

*   实现了 **Jacobi 迭代算法**，能够高效处理大规模稀疏线性系统。
*   利用多线程并行为 R、G、B 三个通道独立求解。

```python
# poisson_blend.py 中的 Jacobi 迭代实现
def solve_jacobi_iterative(coeff_matrix, rhs_vector, max_iterations=100000, tolerance=1e-6):
    diagonal_elements = coeff_matrix.diagonal()
    off_diagonal = coeff_matrix - sparse_matrix.diags(diagonal_elements, 0)
    solution = np.zeros_like(rhs_vector)
    for iter_num in range(max_iterations):
        solution_new = (rhs_vector - off_diagonal.dot(solution)) / diagonal_elements
        # 收敛性检查
        if np.linalg.norm(solution_new - solution) < tolerance:
            break
        solution = solution_new
    return solution
```

## 实验结果

### 结果展示

以下是给定四组样例的运行结果：

| Input | Mask |                            Patch                             | Result |
| :---: | :---: | :---: | ----- |
| ![input1](./Data/completion/input1.jpg) | ![mask1](./Data/completion/input1_mask.jpg) | <img src="./Data/completion/input1_patch.jpg" alt="patch1" style="zoom:67%;" /> | <img src="./Data/results/1.jpg" alt="1" style="zoom:150%;" /> |
| ![input2](./Data/completion/input2.jpg) | ![mask2](./Data/completion/input2_mask.jpg) | ![patch2](./Data/completion/input2_patch.jpg) | <img src="./Data/results/2.jpg" alt="2" style="zoom:150%;" /> |
| ![input3](./Data/completion/input3.jpg) | ![mask3](./Data/completion/input3_mask.jpg) | ![patch3](./Data/completion/input3_patch.jpg) | <img src="./Data/results/3.jpg" alt="3" style="zoom:150%;" /> |
| ![input4](./Data/completion/input4.jpg) | ![mask4](./Data/completion/input4_mask.jpg) | <img src="./Data/completion/input4_patch.jpg" alt="patch4" style="zoom: 50%;" /> | ![4](./Data/results/4.jpg) |

### 结果分析

1.  **拼接效果**：通过 GraphCut 算法，系统成功找到了跨越图像内容的「自然」缝隙。例如在 Task 1 中，缝隙完美避开了主要的物体轮廓，使得拼接在几何结构上非常自然。
2.  **融合效果**：泊松融合显著消除了由于光照、色调不一致导致的接缝痕迹。即使 Patch 块与原图存在明显的色差，融合后的图像在视觉上也达到了高度的统一。
3.  **性能提升**：得益于 Jittor 的卷积加速和多线程 Jacobi 求解器，即使是处理较大分辨率的图像，系统也能在较短时间内给出结果。

## 运行指南

1.  **环境配置**：

    ```bash
    pip install -r requirements.txt
    ```

2.  **运行任务**：

    ```bash
    python image_completion.py -t 1
    ```

## 实验总结

本项目完整实现了图像补全的各项核心算法。在基本要求的基础上，重点通过 **Jittor 卷积加速**、**自主实现 GraphCut** 和 **泊松融合迭代求解器** 提升了程序的性能和自主完成度。目前的稀疏矩阵迭代方案已足以在合理时间内处理常规分辨率图像。
