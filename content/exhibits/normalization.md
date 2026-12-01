# 归一化机制

把激活写成 $X\in\mathbb R^{B\times T\times F}$。画布每行表示一个样本中的一个 Token，每列是一个特征。输入、输出和统计量来自同一张量。

## 三种归约

| 方法 | 本实验的归约轴 | 仿射参数 |
| --- | --- | --- |
| BatchNorm | 固定特征，对批次 $B$ 和位置 $T$ 汇总 | Scale、Bias |
| LayerNorm | 固定样本和 Token，对特征 $F$ 汇总 | Scale、Bias |
| RMSNorm | 固定样本和 Token，对特征 $F$ 汇总均方 | Scale |

以归约组为单位计算均值 $\mu$、总体方差 $v=\operatorname{mean}((x-\mu)^2)$ 和 $\operatorname{RMS}(x)=\sqrt{\operatorname{mean}(x^2)}$。BatchNorm 与 LayerNorm 的输出为：

$$
y=\gamma\frac{x-\mu}{\sqrt{v+\epsilon}}+\beta .
$$

RMSNorm 保留原始中心，仅调整尺度：

$$
y=\gamma\frac{x}{\sqrt{\operatorname{mean}(x^2)+\epsilon}} .
$$

Scale 和 Bias 可以按特征设置。本实验的 RMSNorm 无 Bias。每种归一化对 $BTF$ 个元素执行线性次运算。

## 训练与推理

BatchNorm 训练时使用当前批次统计，真实训练还会累计运行统计。切换到「推理」，本实验直接采用用户提供的冻结均值与方差。LayerNorm 与 RMSNorm 始终根据当前 Token 计算。比较「单 Token」预设中 BatchNorm 的零方差与另两种归约轴的结果。

CNN 常利用 BatchNorm 在批次及空间位置上的统计。自回归 Transformer 推理时常只有一个新 Token，请求的批大小和长度也会变化。逐 Token 的 LayerNorm 或 RMSNorm 让该 Token 的归一化独立于其他请求、填充位置和未来 Token。RMSNorm 的计算省去均值中心化，模型效果仍与架构和训练条件有关。

- [Ioffe 与 Szegedy，Batch Normalization](https://proceedings.mlr.press/v37/ioffe15.html)
- [Ba 等，Layer Normalization](https://arxiv.org/abs/1607.06450)
- [Zhang 与 Sennrich，RMSNorm](https://arxiv.org/abs/1910.07467)
