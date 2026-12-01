## 为什么历史 K/V 可以复用

在因果模型中，位置 $j$ 的隐状态只能读取 $0\ldots j$ 的数据。当序列末尾追加新 Token，旧位置的层输入不变，各层已投影的 Key 和 Value 因而可直接保留。建议先观察 Transformer 的遮罩，再用短 Prompt 比较两条曲线。

Prefill 处理 Prompt 的所有位置，同时得到第一项下一 Token 预测。每次 Decode 为上一次生成的 Token 计算新 Q/K/V，并在每一层追加 K/V。缓存长度到最后为 Prompt 长度加已生成数减一，最后一个预测无需再送入模型。两条路径逐步使用无缓存路径选出的同一上下文，分别计算 Logits 并比较 Greedy 决策。这样可将数值误差与输入序列差异区分开。

## 计算与空间

对当前长度 $T$、模型维度 $D$ 和层数 $L$，重新计算完整上下文的单步块成本是 $O(L(TD^2+T^2D))$。有缓存的单 Token Decode 为 $O(L(D^2+TD))$。实际教学代码使用 NumPy 稠密矩阵乘法，计数包括在遮罩前计算的分数。每个形状 $m\times k$ 和 $k\times n$ 的矩阵乘法增加 $mkn$ 个 Multiply–Accumulate。计数包含输出词表投影，排除归一化、逐元素运算、读写及 Softmax。

本实验报告已保留的 K/V 数组缓冲区字节数。每层两份 $T\times D$ 的 Float64 张量，一共 $2LTD\times8$ 字节。Python 对象、其他激活和拼接过程中复制所需的瞬时缓冲区不包含在这个口径里。

界面还显示本机单次矩阵前向测量的毫秒数，不含回放与网络，包含 Python 调度、NumPy 操作和缓存复制。小模型中计时受系统调度和调用开销影响。重复改变 Prompt 长度时，优先用实际 MAC 和缓存字节比较增长趋势。

## 常见误区 · 缓存会省掉后续的 Attention 吗？

历史 Token 的层激活与 K/V 投影可以复用。新 Token 仍要计算 Q、K、V，并用新 Q 与可见的历史 K 打分并汇聚 V。缓存减少了重复算术，同时增加随上下文长度增长的 K/V 存储和读取。增加生成长度，比较 MAC、字节数和两条路径的 Logits 差值。

## 参考资料

- [Vaswani 等，Attention Is All You Need](https://arxiv.org/abs/1706.03762)
- [Hugging Face Transformers，Caching](https://huggingface.co/docs/transformers/en/cache_explanation)
