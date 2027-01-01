# 媒体计算 · 2025 年秋季

[作业](作业/)包含双边滤波 Notebook、细缝增删书面解答、图像补全和风格迁移实验。双边滤波请在 Notebook 所在目录打开并按顺序运行各单元，滤波结果可重新生成。

两次实验分别进入对应的 `Codes` 目录，在独立环境执行 `python -m pip install -r requirements.txt`，并参考各自报告准备 Jittor 运行环境。

- [图像补全](作业/LAB1%20图像补全/Codes/README.md)可用 `python image_completion.py -t 1` 运行第一组数据。输入和结果在 `Data/` 下。
- [风格迁移](作业/LAB2%20风格迁移/Codes/README.md)在 `config.py` 中选择图片与参数，再执行 `python style_transfer.py`。报告使用迭代动画的最后一帧。

实验输入沿用课程素材，图片归原作者所有。未复跑完整 GPU 训练。
