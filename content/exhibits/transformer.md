## 从一串 ID 到下一个 Token

输入 ID 先查 Embedding 表，再加正弦位置编码，形成 $T\times D$ 矩阵。实验对每个 Token 保留一行。建议先理解 Self-Attention、残差连接和矩阵乘法，再逐步查看各层的「张量形状」和具体数值。

## Decoder-only 的计算路径

模型使用 Pre-LN 与最终归一化。每层先对 $X$ 的行归一化，再执行因果多头注意力和两次残差。

$$
Y=X+\operatorname{MHA}(\operatorname{LN}(X)),\qquad
Z=Y+\operatorname{ReLU}(\operatorname{LN}(Y)W_1)W_2.
$$

按代码的行向量记法，FFN 的第二次投影是将 ReLU 输出右乘 $W_2$。归一化以每一行均值与方差为准，分母加 $10^{-5}$ 后开平方，缩放与偏移固定为 1 和 0。因果矩阵屏蔽未来位置，注意力输出会沿特征维拼接并投影。

正弦位置编码的第 $2i$ 维为 $\sin(p/10000^{2i/D})$，第 $2i+1$ 维为对应的余弦。输出概率由最后一次归一化后的表示右乘词表投影，再对每行应用 Softmax。

每层的稠密教学实现中，注意力点积及加权求和需要 $O(T^2D)$，线性投影和 FFN 需要 $O(TD^2)$。显式保存所有注意力头时，其权重占 $O(HT^2)$ 空间。

## 权重和训练边界

默认权重由种子产生且未经训练，概率只能反映当前矩阵运算。合成训练预设固定 Embedding 和 Decoder 块，用递增序列的下一个 ID 作为训练标签，仅以交叉熵更新输出投影。查看训练 Loss，再切到最后位置的预测分布，观察读出如何改变。这项实验只验证输出层学习机制。

## 常见误区 · Transformer 层只有 Attention 吗？

Attention 负责跨位置混合信息，FFN 对每个位置单独变换特征。残差、归一化和输出投影也会改变结果。用关键事件查看同一输入经过「因果注意力」和「FFN 与残差」的形状。形状相同仍可能有完全不同的数值。这个展品使用 Decoder-only 结构，原始 Transformer 同时包含 Encoder 和 Decoder。

## 参考资料

- [Vaswani 等，Attention Is All You Need](https://arxiv.org/abs/1706.03762)
- [Xiong 等，On Layer Normalization in the Transformer Architecture](https://arxiv.org/abs/2002.04745)
