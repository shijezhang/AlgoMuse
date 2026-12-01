"""单 Token 奖励任务上的 GRPO，使用可穷举的精确 KL 正则。"""

import numpy as np

from ..core import Exhibit, Param, softmax, view
from .ppo import clipped_surrogate


ANSWERS = np.array([4, 8, 11, 12])
TARGET = 12
LABELS = [str(value) for value in ANSWERS]
REWARD_MODES = {"graded": "按答案距离评分", "binary": "仅正确答案得分", "equal": "所有答案同分"}


def reward_for(mode):
    if mode == "binary":
        return (ANSWERS == TARGET).astype(float)
    if mode == "equal":
        return np.full(len(ANSWERS), 0.5)
    return np.maximum(0, 1 - np.abs(ANSWERS - TARGET) / 8)


def group_advantages(rewards):
    mean = float(rewards.mean())
    centered = rewards - mean
    sigma = float(np.sqrt(np.mean(centered**2)))
    if sigma <= 1e-12:
        return mean, sigma, np.zeros_like(rewards)
    return mean, sigma, centered / sigma


def exact_kl(logits, reference):
    # 离散空间只有四个动作，直接求和可得到真实 KL。
    shifted = logits - np.max(logits)
    log_policy = shifted - np.log(np.exp(shifted).sum())
    probabilities = np.exp(log_policy)
    log_ratio = log_policy - np.log(reference)
    kl = float(probabilities @ log_ratio)
    gradient = probabilities * (log_ratio - kl)
    return kl, gradient, probabilities, log_policy


def grpo_gradient(logits, reference, actions, old_logp, advantages, clip, beta):
    kl, kl_gradient, probabilities, log_probabilities = exact_kl(logits, reference)
    ratios = np.exp(log_probabilities[actions] - old_logp)
    raw, bounded, terms, flat = clipped_surrogate(ratios, advantages, clip)
    coefficients = np.where(flat, 0, ratios * advantages) / len(actions)
    log_gradient = np.eye(len(logits))[actions] - probabilities
    gradient = coefficients @ log_gradient - beta * kl_gradient
    return float(terms.mean() - beta * kl), gradient, ratios, raw, bounded, terms, flat, kl


def run(params, trace):
    mode = params["reward"]
    rewards_by_action = reward_for(mode)
    logits = np.zeros(len(ANSWERS))
    reference = softmax(logits)
    history = [float(reference @ rewards_by_action)]
    round_index = updates = 0
    degenerate_groups = 0

    def policy_views():
        policy = softmax(logits)
        return [
            view("line", "策略期望奖励", series=[{"name": "精确期望", "points": list(enumerate(history))}],
                 xLabel="更新次数", yLabel="奖励"),
            view("bars", "当前答案概率", values=policy, labels=LABELS),
            view("table", "给定任务：选择最接近 12 的候选答案", columns=["答案", "规则奖励", "参考策略 P", "当前策略 P"],
                 rows=[[label, float(reward), float(ref), float(current)] for label, reward, ref, current
                       in zip(LABELS, rewards_by_action, reference, policy)]),
        ]

    trace.emit("初始化参考策略", "冻结均匀参考分布。每个候选答案只对应一个可验证的离散动作。", {
        "reference": reference, "policy": reference, "reward_by_action": rewards_by_action, "views": policy_views(),
    }, {"当前期望奖励": history[-1], "已更新次数": updates})
    for round_index in range(1, params["rounds"] + 1):
        trace.check()
        old_policy = softmax(logits)
        actions = trace.rng.choice(len(logits), size=params["group_size"], replace=True, p=old_policy)
        rewards = rewards_by_action[actions]
        old_logp = np.log(old_policy[actions])
        mean, sigma, advantages = group_advantages(rewards)
        degenerate_groups += int(sigma <= 1e-12)
        sampling_metrics = {
            "组编号": round_index, "组大小": len(actions), "组内平均奖励": mean,
            "组内奖励标准差": sigma, "组优势均值": float(advantages.mean()), "零方差组累计": degenerate_groups,
        }
        rows = [
            [i + 1, LABELS[action], float(old_policy[action]), float(reward), float(advantage)]
            for i, (action, reward, advantage) in enumerate(zip(actions, rewards, advantages))
        ]
        trace.emit("组采样与相对优势", "从当前旧策略有放回采样。组内奖励减均值、除总体标准差，方差为零时优势设为 0。", {
            "sampled_actions": actions, "rewards": rewards, "advantages": advantages, "old_policy": old_policy,
            "views": [
                view("bars", "组内逐样本奖励", values=rewards, labels=[f"#{i + 1}" for i in range(len(actions))]),
                view("bars", "组内标准化优势", values=advantages, labels=[f"#{i + 1}" for i in range(len(actions))]),
                view("table", "组内奖励与优势", columns=["样本", "答案", "旧概率", "奖励", "标准化优势"], rows=rows),
                *policy_views(),
            ],
        }, sampling_metrics)
        for epoch in range(1, params["epochs"] + 1):
            objective, gradient, ratios, raw, bounded, terms, flat, kl = grpo_gradient(
                logits, reference, actions, old_logp, advantages, params["clip"], params["beta"],
            )
            before = softmax(logits)
            logits += params["rate"] * gradient
            current_kl, _, after, _ = exact_kl(logits, reference)
            updates += 1
            history.append(float(after @ rewards_by_action))
            step_rows = [
                [i + 1, LABELS[action], float(advantage), float(ratios[i]), float(raw[i]), float(bounded[i]),
                 float(terms[i]), "零优势" if advantage == 0 else "平坦" if flat[i] else "生效"]
                for i, (action, advantage) in enumerate(zip(actions, advantages))
            ]
            update_metrics = {
                **sampling_metrics, "Epoch": epoch, "已更新次数": updates,
                "GRPO 目标（更新前）": objective, "裁剪目标（更新前）": float(terms.mean()),
                "精确 KL（更新前）": kl, "KL 惩罚（更新前）": params["beta"] * kl,
                "精确 KL": current_kl, "目标裁剪比例": float(flat.mean()),
                "梯度范数": float(np.linalg.norm(gradient)), "当前期望奖励": history[-1],
                "正确答案概率": float(after[-1]),
            }
            trace.emit("裁剪目标与策略更新", "保留采样时的旧概率。取每个样本的较小目标项，扣除冻结参考策略的精确 KL，执行梯度上升。", {
                "gradient": gradient, "policy_before": before, "policy_after": after, "reference": reference,
                "views": [
                    view("table", "组目标逐项（更新前）",
                         columns=["样本", "答案", "A", "Ratio", "ρA", "Clip × A", "取较小项", "代理目标梯度"], rows=step_rows),
                    *policy_views(),
                ],
            }, update_metrics, event_type="policy_update")
    metrics = {**update_metrics, "初始期望奖励": history[0], "参考正确答案概率": float(reference[-1])}
    trace.emit("训练完成", "期望奖励用当前策略对四个答案的规则奖励加权求和。参考策略全程冻结。", {
        "policy": after, "reference": reference, "views": policy_views(),
    }, metrics, event_type="complete")
    return {
        "policy": after, "reference": reference, "reward_by_action": rewards_by_action,
        "expected_reward_history": history, "metrics": metrics,
    }


EXHIBITS = [Exhibit(
    "grpo", "post-training", "GRPO", "Group Relative Policy Optimization",
    "在可验证答案任务中观察组内相对优势、裁剪、冻结参考与精确 KL 如何改变策略。",
    "高级", ["RL", "强化学习", "KL", "组内优势", "DeepSeekMath"], [
        Param("reward", "奖励分布", "select", "graded", "比较稠密奖励、稀疏奖励与零方差控制组。", options=REWARD_MODES),
        Param("group_size", "Group Size", "integer", 12, "每组从旧策略有放回采样的回答数。", 2, 24, 1),
        Param("rounds", "采样组数", "integer", 15, "每次重新采样时冻结一份旧策略概率。", 1, 45, 1),
        Param("epochs", "每组训练 Epoch", "integer", 3, "每次复用当前组的采样与优势。", 1, 6, 1),
        Param("rate", "学习率", "number", 0.5, "对裁剪目标扣除 KL 惩罚后做梯度上升。", 0.01, 2, 0.01),
        Param("clip", "Clip Range", "number", 0.2, "限制代理目标中策略改进方向上的概率比值贡献。", 0.02, 0.6, 0.01),
        Param("beta", "Beta · KL 权重", "number", 0.08, "约束当前策略偏离初始参考分布的程度。", 0, 1, 0.01),
    ], run, {
        "稀疏奖励": {"reward": "binary", "group_size": 8},
        "参考策略约束": {"beta": 0.65, "clip": 0.1},
        "组内奖励完全相同": {"reward": "equal", "beta": 0.12},
    }, "beta", "line", compare_options=("group_size", "reward", "clip"),
)]
