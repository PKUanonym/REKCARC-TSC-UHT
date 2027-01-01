# 多媒体技术 · 2025 年春季

`HW` 下的六次作业依次为红蓝立体画、信息熵计算、QAM 调制解调、最优编码、自适应算术编码和矢量量化。HW1 使用 Python 和 Pillow，在作业目录运行 `python main.py`。HW5 可用 `c++ -std=c++17 main.cpp -o codec` 编译，再用 `./codec enc 101101` 试算。HW3 只收录个人分析，课程演示程序可在[原有 QAM 目录](../QAM信号调制/)查找。

## 图像视频实验

两次实验分别在自己的目录中运行。建议分别创建 Python 3.11 虚拟环境，在各自目录执行 `python -m pip install -r requirements.txt`。输入文件沿用本仓库已有资料，运行前按下表复制到自己的工作副本。

| 工作目录 | 需要复制的输入 | 运行示例 |
| --- | --- | --- |
| [实验一](HW/图像视频实验一/) | [lena.bmp](../lab1/exp1/lena.bmp) 与 [cars.avi](../lab1/图像视频实验一/cars.avi) 放在实验根目录 | 依次执行 `python Exp1/main.py`、`python Exp2/main.py`、`python Exp3/main.py` |
| [实验二](HW/图像视频实验二/) | 从[实验二资料](../lab2/图像视频实验二/)复制 `DataSet/`、`AllImages.txt` 和 `QueryImages.txt`，保留数据集子目录 | `python main.py --bins 16 --method euclidean` |

报告保留了对比图。实验一第二部分的逐次量化图可运行程序重新生成。
