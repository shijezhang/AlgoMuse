## 核心思想

自注意力让每个位置根据内容，从序列内不同位置收集信息。Query 表示当前在查询什么，Key 决定这个位置如何与查询匹配，Value 是用于汇聚的内容。Q、K、V 共同来自当前序列，这种操作用于 Transformer 的上下文建模。建议先熟悉矩阵乘法、点积和 Softmax。

## 数学与复杂度

输入 $X\in\mathbb{R}^{n\times d}$ 分别乘上 $W_Q,W_K,W_V\in\mathbb{R}^{d\times d}$。将结果沿特征维均分为 $h$ 个头，每个头的宽度为 $d_h=d/h$。第 $j$ 个注意力头计算

$$
A_j=\operatorname{softmax}_{\mathrm{row}}\left(\frac{Q_j K_j^\top}{\sqrt{d_h}}+M\right),\qquad H_j=A_jV_j.
$$

若 Q、K 分量独立并具有单位方差，点积的方差随 $d_h$ 增长。除以 $\sqrt{d_h}$ 控制分数尺度，降低大维度时 Softmax 过度饱和的风险。因果模式下，未来位置 $j>i$ 的 $M_{ij}$ 等于 $-\infty$，其归一化权重为零。各头输出拼接后右乘 $W_O$。

$$
Y=\operatorname{Concat}(H_1,\dots,H_h)W_O.
$$

投影矩阵乘法耗时 $O(nd^2)$。全序列注意力的分数和加权求和耗时 $O(n^2d)$，显式权重矩阵需 $O(hn^2)$ 空间。热力图的每行代表一个 Query，每列代表一个 Key。行和为 1，列和没有同样约束。

## 实验建议

打开或关闭因果遮罩，观察第一行的归一化概率。保持种子、向量和维度，比较「双向注意力」和「多头因果」。调整头数时，同一投影将以不同方式分头，每头的缩放系数也会变化。投影用固定种子随机生成，权重热力图表达的是矩阵计算关系，来自未经训练的参数。

## 常见误区 · 权重能解释模型为什么做出决定吗？

权重只描述某一层、某一头怎样混合 Value。权重大的位置若 Value 很小，对当前加权结果的作用也可能很小。最终预测还经过输出投影等运算。对照「注意力权重」「Value」和「加权输出」理解计算，有归因需求时可额外检验删改输入造成的输出变化。

## 参考资料

- [Vaswani 等，Attention Is All You Need](https://arxiv.org/abs/1706.03762)
- [Jain 与 Wallace，Attention is not Explanation](https://aclanthology.org/N19-1357/)
