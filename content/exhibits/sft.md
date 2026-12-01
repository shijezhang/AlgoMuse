## 从示范答案学习

SFT 让模型提升正确下一 Token 在给定前缀下的概率。这里用「判断奇偶」和「判断大小」合成短指令。序列包含用户、任务、数字、助理边界、答案和 EOS。验证数字 4、7 从训练集中保留。先了解 Softmax、交叉熵和梯度下降。

## 标签、掩码与参数更新

在输入为截至位置 $t$ 的真实前缀时，标签为 $y_{t+1}$。本实验给固定的前缀特征 $x_t$ 配置训练权重 $W$。每行 Logits 为 $z_t=x_tW$，概率为 $p_t=\operatorname{softmax}(z_t)$。

$$
L=-\frac{\sum_t m_t\log p_t[y_{t+1}]}{\sum_t m_t},\qquad
\nabla_W L=\frac{\sum_t m_t x_t^\top (p_t-\operatorname{onehot}(y_{t+1}))}{\sum_t m_t}.
$$

界面中的 Mask 为 0 时，对应位置对 Loss 和梯度的贡献为零。回答掩码模式只用答案和 EOS。训练仍然能看到整段指令作为前缀。改变 Mask 后，两种训练曲线分别按各自参与位置取平均，验证曲线始终用回答和 EOS，适合横向观察。

Teacher Forcing 在预测每个位置时提供真实历史。自由生成从 Prompt 开始，用模型刚预测的 Token 更新前缀，连续执行最多三步或直到 EOS。因此早一步错误会改变后续输入。切换「预测前后」和「Greedy 自回归输出」可以分别检查正确答案概率和实际生成轨迹。

前缀特征包含上一个 Token、已读到的任务及输入数字的奇偶和阈值指示。这个手工特征让未见过的数字共享已学信号，是教学先验。模型只学习线性权重，验证结果适用于该合成任务。特征大小 $F$、词表 $V$、位置数 $N$ 时，每次全批更新主要成本为 $O(NFV)$。

## 常见误区 · 回答掩码会隐藏用户 Prompt 吗？

掩码选择哪些下一 Token 参与监督损失。用户 Prompt 仍作为预测回答的条件。切换掩码后，查看逐位置 Loss 和标签表，再比较留出样本的自由生成。训练 Loss 下降说明有监督标签更容易预测，生成质量还受错误前缀的累积影响。

## 参考资料

- [Ouyang 等，Training Language Models to Follow Instructions with Human Feedback](https://arxiv.org/abs/2203.02155)
- [Bengio 等，Scheduled Sampling for Sequence Prediction with Recurrent Neural Networks](https://arxiv.org/abs/1506.03099)
