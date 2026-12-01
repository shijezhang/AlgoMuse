"""条件 Categorical 策略上的 Direct Preference Optimization。"""

import numpy as np

from ..core import Exhibit, Param, softmax, view

PROMPTS = ["用一句话解释自注意力", "排序时如何保留同值元素的顺序？", "缓存为什么能加快逐步生成？"]
RESPONSES = [
    ["按权重汇聚序列中的表示。", "注意力每次随机挑一个位置。", "用 Query 和 Key 给 Value 分配权重。"],
    ["比较相等时保留原有相对顺序。", "重复元素要先删除。", "可以选择稳定的排序实现。"],
    ["因果模型只为新位置补算 K 和 V。", "缓存改变每步预测标签。", "历史位置的 K/V 可以复用。"],
]
PAIRS = [(0, 2, 1), (0, 0, 1), (1, 0, 1), (1, 0, 2), (2, 2, 1), (2, 0, 1)]


def log_softmax(logits):
    shifted = logits - logits.max(axis=-1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=-1, keepdims=True))


def dpo_objective(policy, reference, pairs, beta):
    log_policy, log_reference = log_softmax(policy), log_softmax(reference)
    gradient = np.zeros_like(policy)
    records = []
    for prompt, chosen, rejected in pairs:
        policy_gap = log_policy[prompt, chosen] - log_policy[prompt, rejected]
        ref_gap = log_reference[prompt, chosen] - log_reference[prompt, rejected]
        margin = policy_gap - ref_gap
        scaled = beta * margin
        loss = float(np.logaddexp(0, -scaled))
        # 同一个 Prompt 的两个 log-softmax 相减，归一化项会消去。
        winner_gradient = -beta * np.exp(-np.logaddexp(0, scaled)) / len(pairs)
        gradient[prompt, chosen] += winner_gradient
        gradient[prompt, rejected] -= winner_gradient
        records.append({
            "prompt": prompt, "chosen": chosen, "rejected": rejected,
            "policy_chosen": float(log_policy[prompt, chosen]), "policy_rejected": float(log_policy[prompt, rejected]),
            "ref_chosen": float(log_reference[prompt, chosen]), "ref_rejected": float(log_reference[prompt, rejected]),
            "preference_margin": float(margin), "beta_margin": float(scaled), "loss": loss,
        })
    return float(np.mean([entry["loss"] for entry in records])), gradient, records


def run(params, trace):
    reference = trace.rng.normal(0, .3, (len(PROMPTS), len(RESPONSES[0])))
    reference.setflags(write=False)
    policy = reference.copy()
    initial_probs = softmax(policy)
    fixed_probs = softmax(reference)
    fixed_log = log_softmax(reference)
    pairs = PAIRS + [(0, 1, 2), (1, 1, 0)] if params["dataset"] == "conflict" else PAIRS
    selected_prompt = int(params["prompt"])
    curve = []
    for step in range(params["steps"]+1):
        trace.check()
        loss, gradient, records = dpo_objective(policy, reference, pairs, params["beta"])
        curve.append([step, loss])
        if step == 0 or step == params["steps"] or step % 2 == 0:
            current_probs = softmax(policy)
            current_pairs = [r for r in records if r["prompt"] == selected_prompt]
            prompt_probs = current_probs[selected_prompt]
            reference_probs = fixed_probs[selected_prompt]
            implicit_reward = params["beta"] * (log_softmax(policy[selected_prompt]) - fixed_log[selected_prompt])
            metrics = {"更新次数": step, "DPO Loss": loss, "Beta": params["beta"],
                       "平均 Preference Margin": float(np.mean([r["preference_margin"] for r in records])),
                       "梯度 L2 范数": float(np.linalg.norm(gradient))}
            trace.emit("对齐起点" if step == 0 else "优化完成" if step == params["steps"] else "偏好更新",
                "用当前策略相对冻结参考的对数概率差计算每个偏好对的真实损失。", {
                    "prompt": PROMPTS[selected_prompt], "policy_logits": policy, "reference_logits": reference,
                    "policy_probabilities": current_probs, "reference_probabilities": fixed_probs,
                    "pairs": records, "gradient": gradient, "implicit_reward": implicit_reward,
                    "views": [
                        view("line", "DPO Loss · 全部偏好对", xLabel="更新次数", yLabel="Loss",
                             series=[{"name": "DPO Loss", "points": curve}]),
                        view("bars", "隐式奖励 · β(log π − log 参考)", values=implicit_reward,
                             labels=[f"候选 {i+1}" for i in range(len(prompt_probs))]),
                        view("table", PROMPTS[selected_prompt], columns=["候选回答", "冻结参考 / 起点", "当前策略", "隐式奖励"],
                             rows=list(zip(RESPONSES[selected_prompt], reference_probs, prompt_probs, implicit_reward))),
                        view("table", "Chosen / Rejected 的 Log Probability",
                             columns=["Chosen", "Rejected", "策略 log p+", "策略 log p−", "参考 log p+", "参考 log p−",
                                      "Margin", "Loss"],
                             rows=[[RESPONSES[selected_prompt][r["chosen"]], RESPONSES[selected_prompt][r["rejected"]],
                                    r["policy_chosen"], r["policy_rejected"], r["ref_chosen"], r["ref_rejected"],
                                    r["preference_margin"], r["loss"]] for r in current_pairs]),
                    ],
                }, metrics, event_type="complete" if step == params["steps"] else "policy_update" if step else "state")
        if step < params["steps"]:
            policy -= params["rate"] * gradient
    return {"initial_policy": initial_probs, "policy": current_probs, "reference": fixed_probs,
            "loss": curve, "pairs": records, "metrics": metrics}


EXHIBITS = [Exhibit(
    "dpo", "post-training", "直接偏好优化", "Direct Preference Optimization",
    "用同一 Prompt 的成对偏好更新条件策略，并与冻结参考模型比较对数概率。",
    "高级", ["DPO", "Reference Model", "Log Probability", "Preference Margin"], [
        Param("dataset", "偏好数据", "select", "consistent", "冲突数据增加与已有判断相反的比较。",
              options={"consistent": "一致偏好", "conflict": "冲突偏好"}),
        Param("prompt", "查看 Prompt", "select", "0", "选择画布中展示概率和比较明细的 Prompt，训练始终使用所有样本。",
              options={str(i): text for i,text in enumerate(PROMPTS)}),
        Param("beta", "Beta", "number", .6, "缩放策略相对参考的 Preference Margin。", .05, 3, .05),
        Param("steps", "训练步数", "integer", 36, "每步对所有偏好对计算平均梯度。", 1, 100, 1),
        Param("rate", "学习率", "number", .6, "全批次梯度下降的步长。", .01, 2, .01),
    ], run, {"一致偏好": {"dataset": "consistent"}, "加入冲突标注": {"dataset": "conflict"},
             "提高 Beta": {"beta": 2.4}}, "beta", "line",
)]
