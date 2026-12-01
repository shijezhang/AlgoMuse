## 核心思想

把同一题下的一组候选答案互相比较。组内平均奖励作为基线，某个答案优于同组平均时，提高它在该题下的概率。GRPO 和 PPO 都复用旧策略样本以及裁剪代理目标，PPO 的 GAE 依赖 Critic，而 GRPO 的组内基线直接由同一题的多个采样奖励获得。它适用于能够比较或验证多个回答质量的任务。建议先理解 PPO 的概率比值和 KL 散度。

这里的一道题要求选出最接近 12 的候选答案。每个答案是单个离散 Token，规则能计算距离奖励、精确匹配奖励或等值控制奖励。

## 数学与复杂度

该实现基于 DeepSeekMath v3 §4.1.2 的 Outcome Supervision，采用单 Token、单题、固定参考策略、直接求和 KL 的教学变体。从冻结旧策略有放回采样 $G$ 个答案 $a_i$。令 $r_i$ 为规则奖励，组内用总体标准差归一化。

$$
\bar r=\frac{1}{G}\sum_i r_i,\quad
\sigma=\sqrt{\frac{1}{G}\sum_i(r_i-\bar r)^2},\quad
\hat A_i=(r_i-\bar r)/\sigma.
$$

若 $\sigma$ 为零，组内规则给不出相对排序，令所有 $\hat A_i=0$。若当前策略已经偏离参考策略，正则项仍可推动策略向参考靠近。给定采样批次，旧策略与优势均固定。

$$
\rho_i=\frac{\pi_\theta(a_i)}{\pi_{\rm old}(a_i)},\qquad
J=\frac1G\sum_i\min\!\left(\rho_i\hat A_i,\operatorname{clip}(\rho_i,1-\epsilon,1+\epsilon)\hat A_i\right)-\beta D_{\rm KL}(\pi_\theta\Vert\pi_{\rm ref}).
$$

原论文式（4）以采样项估计 KL。此处动作空间仅有四个结果，直接求精确值和解析梯度，避免引入随机 KL 估计的方差与采样分布问题。

$$
D_{\rm KL}=\sum_a\pi_\theta(a)\log\frac{\pi_\theta(a)}{\pi_{\rm ref}(a)},\qquad
\frac{\partial D_{\rm KL}}{\partial z_a}=\pi_\theta(a)\left(\log\frac{\pi_\theta(a)}{\pi_{\rm ref}(a)}-D_{\rm KL}\right).
$$

每个组在 $G$ 个样本和 $A$ 个动作下，每次更新的当前向量化实现用 $O(GA)$ 时间和临时空间。真实多 Token 模型要按条件历史评分多个输出位置，处理序列长度和批次，论文还描述重训奖励模型和阶段性刷新参考策略。本实验只对固定规则任务和初始参考分布优化。

## 实验建议

先设「所有答案同分」，观察组内标准差为零与初始参考策略相同时，策略无法从相对奖励获得任何梯度。再试「仅正确答案得分」并减小组大小。许多组可能恰好都采到同类奖励，因而减少可用的学习信号。提高 Beta 并对比相同起点下的期望奖励和 KL。每组的平均奖励有采样波动，期望奖励直接用当前概率加权四个答案得分。

## 常见误区 · 省去 Critic 就省去了优势估计吗？

GRPO 用同一问题的一组候选奖励估计相对优势，组均值充当基线，因此可以省去单独训练的价值网络。「组内奖励完全相同」会让本实验的组优势为零。此时若策略已偏离参考，KL 项仍可能产生回拉梯度。组大小会影响样本成本与优势的稳定性。

## 参考资料

- [Shao 等，DeepSeekMath v3 §4.1 Group Relative Policy Optimization](https://arxiv.org/html/2402.03300v3#S4.SS1)
- [Schulman 等，Proximal Policy Optimization Algorithms](https://arxiv.org/abs/1707.06347)
