## 从成对偏好更新策略

数据由 Prompt、Chosen 和 Rejected 构成。实验对每个 Prompt 的三项候选回答维护一个 Categorical 策略，采用相同的初始化建立冻结参考。建议先了解对数概率、交叉熵与梯度下降。

## 目标函数

令 $\ell_\pi(y)=\log\pi(y\mid x)$，$\ell_r(y)$ 是冻结参考的对数概率。对于同一个 Prompt $x$，比较 Chosen $y_w$ 和 Rejected $y_l$。

$$
m=\ell_\pi(y_w)-\ell_\pi(y_l)-\ell_r(y_w)+\ell_r(y_l),\qquad
L=-\log\sigma(\beta m).
$$

初始策略分布与参考相同，Margin 为 0，每对的 Loss 为 $\log2$。同一 Prompt 下两个 log-softmax 共用归一化项并相消，所以本 Categorical 模型对 Chosen 和 Rejected Logits 的梯度分别是 $-\beta\sigma(-\beta m)$ 和其相反数。批次取均值再做梯度下降。第三项的 Logit 对这对样本的梯度为零，其概率仍会受 Softmax 归一化影响。生产序列模型的回答对数概率通常按回答 Token 的条件对数概率累加。

将偏好数据切换成冲突标注后，同一对候选可同时受到相反的更新信号。调整 Beta 时，观察实际 Margin 和策略概率。Beta 同时缩放目标的输入和梯度，有限步数下的变化还受学习率、初值和样本影响。仅从单个训练时点的 Margin 无法判定模型质量。

若有 $P$ 个 Prompt、每个 $V$ 项候选，以及 $B$ 个偏好对，每个全批训练步骤成本为 $O(PV+B)$。本实验从固定候选里选择，不生成自然语言，也不使用人工之外的奖励模型。

## 常见误区 · DPO 没有单独的 Reward Model，就没有奖励建模吗？

偏好对仍承载奖励信息。DPO 用策略与冻结参考的对数概率差表达隐式奖励，比较同一问题两个答案的相对偏好。用「加入冲突标注」预设查看相反标注如何抵消更新，冻结参考提供的约束不会替标注决定哪个答案正确。

## 参考资料

- [Rafailov 等，Direct Preference Optimization: Your Language Model Is Secretly a Reward Model](https://arxiv.org/abs/2305.18290)
