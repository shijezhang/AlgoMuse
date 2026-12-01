"""训练带固定因果前缀特征的小型 Next-Token 线性模型。"""

import numpy as np

from ..core import Exhibit, Param, softmax, view

VOCAB = ["BOS", "USER", "ASSISTANT", "EOS", "判断奇偶", "判断大小",
         *[str(i) for i in range(10)], "偶数", "奇数", "小于五", "至少五"]
IDS = {name: i for i, name in enumerate(VOCAB)}
TASKS = [IDS["判断奇偶"], IDS["判断大小"]]
DIGITS = [IDS[str(i)] for i in range(10)]


def sequence(task, digit):
    label = ("偶数", "奇数")[digit % 2] if task == TASKS[0] else ("小于五", "至少五")[int(digit >= 5)]
    return [IDS["BOS"], IDS["USER"], task, DIGITS[digit], IDS["ASSISTANT"], IDS[label], IDS["EOS"]]


def prefix_features(prefix):
    # 所有特征只读已提供的前缀。共享特征令未见数字也能被预测。
    encoded = np.zeros(len(VOCAB) + 5)
    encoded[prefix[-1]] = 1
    if len(prefix) >= 3:
        encoded[len(VOCAB) + TASKS.index(prefix[2])] = 1
    if len(prefix) >= 4:
        digit = DIGITS.index(prefix[3])
        encoded[len(VOCAB) + 2] = digit % 2
        encoded[len(VOCAB) + 3] = digit >= 5
    encoded[-1] = 1
    return encoded


def make_batch(sequences, answer_only):
    inputs, targets, active = [], [], []
    for tokens in sequences:
        for position in range(1, len(tokens)):
            inputs.append(prefix_features(tokens[:position]))
            targets.append(tokens[position])
            active.append(not answer_only or position >= 5)
    return np.array(inputs), np.array(targets), np.array(active)


def masked_loss(weights, inputs, labels, active):
    logits = inputs @ weights
    probs = softmax(logits)
    rows = np.arange(len(labels))
    # 减去 log-sum-exp 避免直接对很小的概率取对数。
    shifted = logits - logits.max(axis=1, keepdims=True)
    cross_entropy = np.log(np.exp(shifted).sum(axis=1)) - shifted[rows, labels]
    errors = probs.copy()
    errors[rows, labels] -= 1
    gradient = inputs.T @ (errors * active[:, None]) / active.sum()
    return float(cross_entropy[active].mean()), gradient, logits, probs, cross_entropy


def generate(weights, prompt):
    tokens = prompt.copy()
    for _ in range(3):
        sampled = int(np.argmax(prefix_features(tokens) @ weights))
        tokens.append(sampled)
        if sampled == IDS["EOS"]:
            break
    return [VOCAB[t] for t in tokens[len(prompt):]]


def answer_probs(weights, examples):
    inputs = np.array([prefix_features(tokens[:5]) for tokens in examples])
    return softmax(inputs @ weights)[np.arange(len(examples)), [s[5] for s in examples]]


def prepare(scenario):
    tasks = TASKS if scenario == "mixed" else [TASKS[0 if scenario == "parity" else 1]]
    held_out = {4, 7}
    train = [sequence(task, digit) for task in tasks for digit in range(10) if digit not in held_out]
    validation = [sequence(task, digit) for task in tasks for digit in sorted(held_out)]
    return train, validation


def run(params, trace):
    train, validation = prepare(params["scenario"])
    batch = make_batch(train, params["mask_prompt"])
    val_batch = make_batch(validation, True)
    weights = trace.rng.normal(0, .06, (len(VOCAB) + 5, len(VOCAB)))
    teaching = train[0]
    teaching_batch = make_batch([teaching], params["mask_prompt"])
    before_train = answer_probs(weights, train)
    before_val = answer_probs(weights, validation)
    before_rollout = generate(weights, validation[0][:5])
    curves = [[], []]
    for step in range(params["steps"] + 1):
        trace.check()
        loss, gradient, _, probs, _ = masked_loss(weights, *batch)
        val_loss, _, _, _, _ = masked_loss(weights, *val_batch)
        curves[0].append([step, loss])
        curves[1].append([step, val_loss])
        if step == 0 or step == params["steps"] or step % 3 == 0:
            _, _, sample_logits, sample_probs, sample_losses = masked_loss(weights, *teaching_batch)
            _, labels, active = teaching_batch
            train_answer, val_answer = answer_probs(weights, train), answer_probs(weights, validation)
            rollout = generate(weights, validation[0][:5])
            formatted = [[VOCAB[teaching[i]], VOCAB[label], int(mask), float(sample_probs[i, label]),
                          float(sample_losses[i]) if mask else None] for i,(label,mask) in enumerate(zip(labels,active))]
            metrics = {"更新次数": step, "训练交叉熵": loss, "验证回答交叉熵": val_loss,
                       "训练集正确答案平均概率": float(train_answer.mean()),
                       "验证集正确答案平均概率": float(val_answer.mean()),
                       "梯度 L2 范数": float(np.linalg.norm(gradient))}
            trace.emit("训练前" if step == 0 else "训练完成" if step == params["steps"] else "监督更新",
                "Teacher Forcing 为每个位置提供真实前缀；自由生成用自己的预测接续。"
                if step == 0 else "按掩码平均交叉熵计算梯度，以同一学习率更新线性读出权重。", {
                    "labels": labels, "loss_mask": active, "logits": sample_logits,
                    "sample": [VOCAB[t] for t in teaching], "sample_probs": sample_probs,
                    "gradient": gradient, "validation_target": VOCAB[validation[0][5]], "greedy_rollout": rollout,
                    "views": [
                        view("line", "训练与验证交叉熵", xLabel="更新次数", yLabel="Loss", series=[
                            {"name": "训练（当前掩码）", "points": curves[0]}, {"name": "验证（仅回答）", "points": curves[1]}]),
                        view("table", "Teacher Forcing · 标签与掩码", columns=["当前 Token", "下一个 Label", "Mask",
                              "正确 Token 概率", "参与 Loss"], rows=formatted),
                        view("matrix", "训练样本的 Logits", values=sample_logits, columns=VOCAB,
                             rows=[f"位置 {i+1}" for i in range(len(labels))], scale="diverging"),
                        view("table", "保留样本 · 预测前后", columns=["任务与输入", "答案", "训练前", "当前"],
                             rows=[[f"{VOCAB[t[2]]} · {VOCAB[t[3]]}", VOCAB[t[5]], float(b), float(p)]
                                   for t,b,p in zip(validation,before_val,val_answer)]),
                        view("tokens", "验证样本 · Greedy 自回归输出", items=[{"text": t, "active": True} for t in rollout]),
                    ],
                }, metrics, event_type="complete" if step == params["steps"] else "state")
        if step < params["steps"]:
            weights -= params["rate"] * gradient
    return {"train_before": before_train, "train_after": train_answer, "validation_before": before_val,
            "validation_after": val_answer, "greedy_before": before_rollout, "greedy_after": rollout,
            "train_loss": curves[0], "validation_loss": curves[1], "metrics": metrics}


EXHIBITS = [Exhibit(
    "sft", "post-training", "监督微调", "Supervised Fine-Tuning",
    "对比真实标签、损失掩码和训练后概率，观察 Teacher Forcing 与自回归生成。",
    "进阶", ["SFT", "Cross-Entropy", "Teacher Forcing", "Loss Mask"],
    [
        Param("scenario", "合成指令", "select", "mixed", "每项指令保留独立的数字 4 和 7 用于验证。",
              options={"mixed": "判断奇偶和大小", "parity": "只判断奇偶", "threshold": "只判断大小"}),
        Param("mask_prompt", "只训练回答", "boolean", True, "开启后忽略指令和输入的标签，保留回答与 EOS。"),
        Param("steps", "参数更新次数", "integer", 54, "采用全批次梯度下降。", 3, 120, 1),
        Param("rate", "学习率", "number", .35, "每步减去学习率与平均梯度的积。", .01, 1.5, .01),
    ], run, {"回答标签掩码": {"mask_prompt": True}, "所有位置参与": {"mask_prompt": False},
             "学习奇偶": {"scenario": "parity", "steps": 75}}, "mask_prompt", "line",
)]
