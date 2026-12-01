# MLP 与反向传播

## 从 XOR 到可训练网络

MLP 用可学习的仿射变换和非线性激活把输入逐层映射为输出。四象限 XOR 的两类交错，单条直线无法分割全部样本。激活函数让多层仿射变换能够表示非线性决策边界。建议先了解矩阵乘法、导数、链式法则和二元分类。

实验使用全批量梯度下降。默认合成训练集和验证集由同一分布中的独立随机样本组成。自定义数据全部用于训练。决策区域按网格中心计算分类概率，色块边缘是近似显示。圆形与方形训练点对应两个真实标签。

## 前向和损失

将一批样本排为矩阵 $A_0=X$，隐藏层计算 $Z_ell=A_{ell-1}W_ell+b_ell$ 和 $A_ell=phi(Z_ell)$，输出层使用 $sigma(z)=1/(1+e^{-z})$。二元交叉熵对样本取均值，代码使用等价的稳定形式。

$$
L=\frac{1}{N}\sum_i\log(1+\exp((1-2y_i)z_i)).
$$

使用概率 $p_i\ge 0.5$ 判为类别 1。Loss 衡量概率质量，准确率只记录阈值两侧的分类是否正确。

## 反向和更新

先对输出 logits 求导，得到 $\Delta_L=(P-Y)/N$。隐藏层将后一层梯度乘以转置权重，再乘激活导数，逐层应用链式法则。

$$
\Delta_\ell=(\Delta_{\ell+1}W_{\ell+1}^{\mathsf T})\odot\phi'(Z_\ell),
\qquad
\nabla_{W_\ell} L=A_{\ell-1}^{\mathsf T}\Delta_\ell,
\quad
\nabla_{b_\ell}L=\sum_i\Delta_{\ell,i}.
$$

更新采用 $W_\ell\leftarrow W_\ell-\eta\nabla_{W_\ell}L$，偏置同理。网络节点显示首个样本的激活或样本梯度贡献，权重更新使用整个批次的合计。初始化帧对采样参数采用中心差分 $(L(\theta+h)-L(\theta-h))/(2h)$，对照解析梯度。ReLU 在零点处不可微，扰动恰好跨越零点时差分与选择的零梯度可以不同。

## 复杂度与应用

设层宽为 $d_0,\ldots,d_L$，一次训练更新的主要计算量为 $O(N\sum_\ell d_{\ell-1}d_\ell)$。反向需要保留 $O(N\sum_\ell d_\ell)$ 个中间激活和 $O(\sum_\ell d_{\ell-1}d_\ell)$ 个权重或梯度。画布的决策区域还计算少量网格点，训练不使用这些网格。

MLP 常见于表格分类、回归、推荐模型和更大架构的前馈子层。提高模型宽度会增加表达容量，仍需要通过验证数据评估泛化。对比 Tanh 和 ReLU 时固定种子、数据、步数和学习率，可观察激活分布与优化轨迹的变化。

## 参考资料

- [Goodfellow、Bengio、Courville，Deep Learning 第 6 章](https://www.deeplearningbook.org/contents/mlp.html)
