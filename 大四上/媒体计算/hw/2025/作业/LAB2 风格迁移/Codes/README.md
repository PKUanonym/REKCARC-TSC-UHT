# 神经风格迁移实验报告

## 实验内容

本实验基于 Jittor 框架，实现了 [Gatys et al. (2016)](https://www.cv-foundation.org/openaccess/content_cvpr_2016/papers/Gatys_Image_Style_Transfer_CVPR_2016_paper.pdf) 的经典算法。通过卷积神经网络（VGG16）提取图像的深度特征，将一张图像的「内容」与另一张图像的「风格」进行合成。

## 算法思路与实现细节

### 核心思路
神经风格迁移的核心是将图像生成看作一个 **优化问题**。我们并不训练网络权重，而是通过反向传播 **直接更新图像像素**，使得生成图在特征空间中同时接近内容图和风格图。

### 实现细节

#### 特征提取
使用预训练的 **VGG16** 模型作为特征提取器。我们冻结了所有权重，仅将其作为前馈网络使用。
*   **内容表示**：选取 `conv4_2` 层（索引 21）。
*   **风格表示**：选取从 `conv1_1` 到 `conv5_1` 的五个层级。

```python
class VGGFeatureExtractor(nn.Module):
    def __init__(self, content_layers, style_layers):
        super(VGGFeatureExtractor, self).__init__()
        vgg = vgg16(pretrained=True)
        self.features = vgg.features
        # 冻结权重
        for param in self.features.parameters():
            param.requires_grad = False
        # ... 存储目标层索引 ...

    def execute(self, x):
        features = {}
        for i, layer in enumerate(self.features.children()):
            x = layer(x)
            if i in self.all_layers:
                features[i] = x
        return features
```

#### 风格表示与 Gram 矩阵
风格被定义为特征图中不同通道间的相关性。通过计算特征图与其自身的内积得到 Gram 矩阵。

```python
def gram_matrix(feature):
    batch_size, n_c, n_h, n_w = feature.shape
    feature_reshaped = feature.view(n_c, n_h * n_w)
    gram = jt.matmul(feature_reshaped, feature_reshaped.transpose(1, 0))
    return gram / (n_h * n_w) # 空间归一化
```

#### 损失函数
我们定义了 `StyleTransferLoss` 类来计算总损失，并在训练开始前预存内容图和风格图的特征目标。

```python
def execute(self, generated_img):
    generated_features = self.feature_extractor(generated_img)

    # 内容损失 (MSE)
    content_loss = jt.array([0.0])
    for layer in self.content_layers:
        content_loss += jt.mean((generated_features[layer] - self.target_content_features[layer]) ** 2)

    # 风格损失 (多层 Gram 矩阵 MSE 加权和)
    style_loss = jt.array([0.0])
    for layer in self.style_layers:
        generated_gram = gram_matrix(generated_features[layer])
        target_gram = self.target_style_grams[layer]
        style_loss += jt.mean((generated_gram - target_gram) ** 2)

    total_loss = self.content_weight * content_loss + self.style_weight * style_loss
    return total_loss, content_loss, style_loss
```

## 结果分析

### 优化过程动画

生成图像随迭代次数的变化，直观地展示了算法从局部纹理重构到全局风格迁移的演进过程。

*   **初始阶段**：由于采用内容图进行初始化，生成图像在早期保留了完整的内容语义，风格特征尚不明显。
*   **中期阶段**：风格特征（如笔触、色彩分布）逐渐渗透，开始与内容语义进行深度融合。
*   **后期阶段**：局部细节进一步精细化，图像在内容保留与风格表现之间达到动态平衡，结构趋于稳定收敛。

图中展示 image3 与 style1 组合迭代 20,000 次后的最后一帧。

![iteration_progress](./Assets/iteration_progress.png)

### 损失函数曲线与收敛性

在典型参数（如 $N=20000, \alpha=5, \beta=1e6$）下：

*   **内容损失**：初始阶段因图像像素被大幅调整以匹配风格，内容损失迅速上升；随后随着优化的进行，内容语义趋于稳定，损失进入平稳下降期。
*   **风格损失**：呈明显的对数下降趋势，反映了 Gram 矩阵所表征的纹理特征在迭代中不断被精准拟合的过程。
*   **总损失**：整体呈现平滑的下降曲线，约在 15000 次迭代后进入平台期。这表明所采用的梯度下降策略在当前参数设定下具有良好的 **数值稳定性与收敛性**。

以 image1 + style3 组合为例，损失函数曲线如下图所示。为方便可视化呈现，前 500 次迭代和后续迭代已经分开绘制。可以看到，在第 15000 次迭代往后，总损失函数、内容损失和风格损失均趋近于稳定收敛。

<img src="./Assets/loss_analysis.png" alt="loss_analysis" style="zoom:24%;" />

### 权重比值分析 $\alpha/\beta$

权重比是控制生成图视觉效果的关键参数：

1.  **强内容约束（高 $\alpha$ / 低 $\beta$）**：生成图高度还原原图细节，仅呈现出轻微的色彩偏移和浅淡的笔触纹理。
2.  **平衡权重**：算法在保留原图语义结构的同时，成功注入了强烈的艺术风格，笔触与色彩过渡自然，视觉观感最为协调。
3.  **强风格驱动（高 $\beta$）**：风格纹理占据主导地位，原图结构发生显著扭曲。虽然具有极强的艺术张力，但容易导致关键内容语义的丢失。

当固定 $\beta=1\mathrm{e}^6$ 时，调整 $\alpha$ 值，经过充分迭代训练后得到的最终结果如下。组合为 image1 + style3。

| $\alpha = 1.0$                                               | $\alpha = 1\mathrm{e}^2$                                     | $\alpha = 1\mathrm{e}^4$                                     | $\alpha = 1\mathrm{e}^6$                                     |
| ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| ![final_result_content_1.0](./Assets/final_result_content_1.0.jpg) | ![final_result_content_1e2](./Assets/final_result_content_1e2.jpg) | ![final_result_content_1e4](./Assets/final_result_content_1e4.jpg) | ![final_result_content_1e6](./Assets/final_result_content_1e6.jpg) |

## 运行指南

### 环境要求
*   Jittor
*   Python 3.x
*   PIL & Numpy
*   Matplotlib (用于分析)

### 运行步骤
1.  **修改配置**：在 `config.py` 中设置图像路径和参数。
2.  **开始训练**：

    ```bash
    python style_transfer.py
    ```
3.  **生成分析图表**：

    ```bash
    # 生成损失曲线
    python analysis_tools.py loss results/loss_history.json
    # 生成进化动画
    python analysis_tools.py gif results/
    ```

## 运行结果展示

在合适的参数下，部分风格迁移的图像结果如下所示。

| 内容图 | 风格图 | 迁移结果 |
| :---: | :---: | :---: |
| <img src="./Images/image1.jpg" alt="image1" style="zoom: 55%;" /> | ![style1](./Images/style1.jpg) | <img src="./Assets/1.jpg" alt="Final" style="zoom:150%;" /> |

|                            内容图                            |            风格图             |       迁移结果       |
| :----------------------------------------------------------: | :---------------------------: | :------------------: |
| <img src="./Images/image2.jpg" alt="image2" style="zoom:50%;" /> | ![Style](./Images/style2.jpg) | ![2](./Assets/2.jpg) |

|             内容图              |            风格图             |                           迁移结果                           |
| :-----------------------------: | :---------------------------: | :----------------------------------------------------------: |
| ![Content](./Images/image3.jpg) | ![Style](./Images/style3.jpg) | <img src="./Assets/3.jpg" alt="Final" style="zoom: 200%;" /> |

|                            内容图                            |                            风格图                            |                          迁移结果                           |
| :----------------------------------------------------------: | :----------------------------------------------------------: | :---------------------------------------------------------: |
| <img src="./Images/image4.jpg" alt="Content" style="zoom:93%;" /> | <img src="./Images/style4.jpg" alt="Style" style="zoom:150%;" /> | <img src="./Assets/4.jpg" alt="Final" style="zoom:250%;" /> |
