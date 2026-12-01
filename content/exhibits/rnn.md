# Vanilla RNN

## 用隐藏状态记录历史

Vanilla RNN 在每个时间步使用相同的权重，把当前输入和上一步隐藏状态结合起来。这样，模型能从历史累积信息，并处理不同长度的序列。先了解矩阵向量乘积、梯度和链式法则。

本实验接收标量序列 $x_1,\ldots,x_T$，将它映射到维度固定的隐藏向量。输出也是标量。权重固定，实验计算前向和反向梯度供观察。用户可直接修改权重尺度、循环矩阵和激活函数。

## 前向递推

初始状态 $h_0=0$。令 $R$ 为循环矩阵，$u$ 为输入权重，$v$ 为输出读出权重，$b$ 为偏置。

$$
z_t=Rh_{t-1}+ux_t+b,\qquad h_t=\phi(z_t),\qquad \widehat y_t=v^{\mathsf T}h_t.
$$

所有时间步都计算输出。为隔离长程传播，Loss 只使用末尾输出 $L=(\widehat y_T-y^*)^2/2$，其中 $y^*$ 是目标。

## BPTT

设 $g_t=\nabla_{h_t}L$。从 $g_T=(\widehat y_T-y^*)v$ 起，逐步传播

$$
\delta_t=g_t\odot\phi'(z_t),\qquad
g_{t-1}=R^{\mathsf T}\delta_t.
$$

由于 $R$、$u$、$b$ 在所有时间步共享，梯度是各步贡献之和。

$$
\nabla_R L=\sum_{t=1}^{T}\delta_t h_{t-1}^{\mathsf T},\qquad
\nabla_u L=\sum_{t=1}^{T}\delta_t x_t,\qquad
\nabla_b L=\sum_{t=1}^{T}\delta_t.
$$

## 为什么梯度会消失或爆炸

选择线性激活与 $R=\alpha I$ 时，$g_{t-1}=\alpha g_t$，因此 $\|g_0\|/\|g_T\|=|\alpha|^T$，前提是末尾梯度非零。分别运行预设中的衰减和放大，可以在曲线中看到实际计算值。比值的分母为零时显示无值。Tanh 的导数为 $1-h_t^2$，单元接近饱和时可能衰减梯度，即使循环矩阵的尺度超过 1。ReLU 在 0 处采用零梯度。

非线性、当前轨迹和矩阵方向共同决定衰减或放大。对一般循环矩阵，只看单个权重大小无法判断实际梯度的变化。完整 BPTT 对隐藏维度 $d$ 和序列长度 $T$ 需要 $O(Td^2)$ 时间，反向存储 $O(Td+d^2)$ 个激活或参数。传统 RNN 可用于小型序列识别和时间序列建模。门控结构、适合的初始化和梯度裁剪可缓解部分训练难题。

## 参考资料

- [Goodfellow、Bengio、Courville，Deep Learning 第 10 章](https://www.deeplearningbook.org/contents/rnn.html)
- [Pascanu、Mikolov、Bengio，On the Difficulty of Training Recurrent Neural Networks](https://proceedings.mlr.press/v28/pascanu13.html)
