# Q-Learning

Agent 在小网格里尝试上下左右移动。撞墙会停在原地，抵达终点结束回合。回合达到步数上限时停止采样，这个截断与环境终止的处理不同。

## Bellman 更新

$$
Q(s,a)\leftarrow Q(s,a) + \alpha\left[r+\gamma(1-\mathbf 1_{\mathrm{terminal}})\max_{a'}Q(s',a')-Q(s,a)\right].
$$

Learning Rate $\alpha$ 决定每步更新幅度，Gamma $\gamma$ 调节未来回报的权重，Epsilon $\epsilon$ 是随机探索的概率。训练时用固定或衰减的 $\epsilon$ 产生动作，利用时在并列最佳动作中随机选择。学习目标始终取后继状态最大 Q，因此这是 off-policy 学习。真正抵达终点时后继价值为 0。画布记录首回合的单步更新、整段训练检查点与固定并列顺序的贪心评估。

## 和策略优化的关系

Q-Learning 学一个动作价值表，再从表推导策略。PPO 直接调整参数化策略的概率，根据优势计算带裁剪的目标，常用 Critic 估计价值。GRPO 从组内奖励比较得到优势，实验中的策略同样直接优化动作概率。它们都能从奖励改进决策，但数据采样、更新对象和使用的估计量各不相同。

加入障碍或调整撞墙惩罚，观察回报与成功率。训练成功率包含探索动作，最终贪心评估使用冻结的 Q-Table。稀疏奖励可能要求更多探索。一次更新扫描四个后继动作，存储开销为 $O(|S||A|)$，适合离散小状态空间。

- [Watkins 与 Dayan，Q-Learning](https://doi.org/10.1023/A:1022676722315)
- [Sutton 与 Barto，Reinforcement Learning: An Introduction](http://incompleteideas.net/book/the-book-2nd.html)
