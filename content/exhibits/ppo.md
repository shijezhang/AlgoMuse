## 核心思想

PPO 交替收集环境经验与更新策略。用采样时冻结的旧策略概率衡量同一个动作在新策略下变了多少。Actor 决定向左或向右，Critic 预测状态的未来折扣回报。两组参数分别更新。PPO 常用于可重复交互的决策环境，也可用于根据奖励训练生成策略。建议先熟悉马尔可夫决策过程、Softmax、时序差分和梯度上升。

实验从五格走廊中间出发。左端陷阱奖励 −1，右端目标奖励 +1，其余转移奖励 −0.04。到达任一端点或最大步数即终止。滑步会以设定概率反向执行动作。策略的动作概率仍对应原始采样动作，因为策略选择的是命令。Actor 和 Critic 使用分离的时刻、位置参数表。

## 数学与复杂度

用冻结的 Critic 由后向前算 Generalized Advantage Estimation。令 $d_t$ 表示当前转移是否终止。

$$
\delta_t=r_t+\gamma(1-d_t)V_{\rm old}(s_{t+1})-V_{\rm old}(s_t),
\qquad
\hat A_t=\delta_t+\gamma\lambda(1-d_t)\hat A_{t+1}.
$$

其中 $\gamma$ 折扣未来奖励，$\lambda$ 控制远期 TD 残差权重。Critic 的监督目标是 $V_{\rm old}(s_t)+\hat A_t$，更新时它被视为常量。可在「反向估计 GAE」逐步核对这些量。

Actor 最大化经验平均的裁剪目标。

$$
\rho_t=\frac{\pi_\theta(a_t\mid s_t)}{\pi_{\rm old}(a_t\mid s_t)},
\qquad
J_{\rm clip}=\frac1N\sum_t\min\!\left(\rho_t\hat A_t,\operatorname{clip}(\rho_t,1-\epsilon,1+\epsilon)\hat A_t\right).
$$

当 $\hat A_t>0$ 且 $\rho_t>1+\epsilon$，或 $\hat A_t<0$ 且 $\rho_t<1-\epsilon$ 时，这一项为常量。其余样本对 Actor 的梯度为 $\rho_t\hat A_t\nabla\log\pi_\theta(a_t\mid s_t)/N$。因此裁剪限制目标中的改进方向贡献，策略本身可继续越过比值阈值。精确边界处两项相交，实现取未裁剪项的导数。

Critic 最小化 $(1/2N)\sum_t\big[V(s_t)-(V_{\rm old}(s_t)+\hat A_t)\big]^2$。本实验用整批更新、独立参数表，无额外熵正则和 Value 裁剪。每轮 $N$ 条转移、动作数 $A$、$E$ 个优化 epoch 时，采样与训练耗时 $O(ENA)$，表和批缓存需 $O(HSA+N)$，其中 $H$ 是步数上限，$S$ 是位置数。绘图通过环境模型精确计算期望，额外耗时 $O(HSA)$，这份评估结果不参与训练。

## 实验建议

收紧 Clip Range 并增加 Actor 学习率，观察目标表中何时出现「平坦」。查看同一采样批次的多个 epoch，旧概率保持不变，当前概率持续更新。设 $\gamma=0$ 时，从起点看到的第一步即时奖励相同，深处的目标奖励不会经未来残差传回。比较滑步概率对可达回报的影响。采样平均回报来自实测轨迹，期望折扣回报采用策略和已知环境的精确期望。

## 常见误区 · Clipping 会严格限制新旧策略的距离吗？

裁剪让部分样本的代理目标变平。它作用在采样动作的概率比值和优势上，多个样本、多个参数更新仍可能把新策略移出该区间。调高 Actor 学习率或增加 Epoch，观察「Ratio」和实际策略变化。实践中可额外监控 KL。

## 参考资料

- [Schulman 等，Proximal Policy Optimization Algorithms](https://arxiv.org/abs/1707.06347)
- [Schulman 等，High-Dimensional Continuous Control Using Generalized Advantage Estimation](https://arxiv.org/abs/1506.02438)
