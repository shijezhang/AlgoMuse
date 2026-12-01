# RoPE 旋转位置编码

对每个 Q 或 K 的相邻两维做二维旋转。画布直接使用同一旋转计算，播放从零转角走到目标位置对应的角度。切换「慢频分量」观察较高索引的分量对。

## 旋转和相对位置

长度为偶数的向量拆成 $d/2$ 对。第 $j$ 对的频率为 $\omega_j=b^{-2j/d}$，位置 $m$ 的转角为 $m\omega_j$：

$$
R(\theta)\binom{x}{y}
=\begin{pmatrix}\cos\theta&-\sin\theta\\\sin\theta&\cos\theta\end{pmatrix}\binom{x}{y}.
$$

同一二维旋转的列向量正交，因此每对分量的范数保持不变。用 $R_m$ 表示全部分量对组成的变换，有：

$$
(R_mq)^\top(R_nk)=q^\top R_{n-m}k .
$$

这个等式固定原始 Q、K；真实模型的内容向量还会随上下文变化。点积随相对位置可能振荡，单个分量对不能保证距离越远分数越小。每个头对一个 Token 旋转的代价为 $O(d)$。

## 和绝对位置编码比较

绝对正弦编码将 $p_m$ 加到输入 Embedding，之后再投影为 Q、K。画布用恒等投影隔离对比，计算 $(q+p_m)^\top(k+p_n)$。测试中把 Q 和 K 的位置同时平移 5，观察加法点积和 RoPE 点积如何变化。RoPE 作用在 Attention 的 Q、K，旋转后的 K 可存入 KV Cache，供之后的查询复用。

- [Su 等，RoFormer](https://arxiv.org/abs/2104.09864)
- [Vaswani 等，Attention Is All You Need](https://arxiv.org/abs/1706.03762)
