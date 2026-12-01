"""在有限时域走廊上实现 PPO-Clip 和 GAE。"""

import numpy as np

from ..core import Exhibit, Param, softmax, view


CELLS = ("陷阱", "走廊 1", "起点", "走廊 3", "目标")
ACTIONS = ("向左", "向右")
START = 2


def transition(position, action, time, horizon):
    following = position + (-1 if action == 0 else 1)
    reward = -1.0 if following == 0 else 1.0 if following == 4 else -0.04
    return following, reward, following in {0, 4} or time + 1 == horizon


def gae(rewards, estimates, following, terminal, gamma, decay):
    # 终止状态的后续价值和优势均为零。
    delta = rewards + gamma * following * ~terminal - estimates
    advantages = np.zeros_like(delta)
    accumulated = 0.0
    for i in range(len(delta) - 1, -1, -1):
        accumulated = delta[i] + gamma * decay * accumulated * (not terminal[i])
        advantages[i] = accumulated
    return delta, advantages


def clipped_surrogate(ratios, advantages, epsilon):
    raw = ratios * advantages
    bounded = np.clip(ratios, 1 - epsilon, 1 + epsilon) * advantages
    terms = np.minimum(raw, bounded)
    # 优势为正时上界截断，优势为负时下界截断。
    flat = ((advantages > 0) & (ratios > 1 + epsilon)) | ((advantages < 0) & (ratios < 1 - epsilon))
    return raw, bounded, terms, flat


def ppo_gradient(logits, state, action, old_prob, advantages, epsilon):
    probabilities = softmax(logits[state])
    ratios = probabilities[np.arange(len(action)), action] / old_prob
    raw, bounded, terms, flat = clipped_surrogate(ratios, advantages, epsilon)
    # Softmax 的 log π(a|s) 对 logits 的梯度是 one-hot(a) - π。
    log_gradient = np.eye(logits.shape[-1])[action] - probabilities
    coefficients = np.where(flat, 0, ratios * advantages) / len(action)
    gradient = np.zeros_like(logits)
    np.add.at(gradient, state, coefficients[:, None] * log_gradient)
    return float(terms.mean()), gradient, ratios, raw, bounded, terms, flat


def value_gradient(values, state, targets):
    residual = values[state] - targets
    gradient = np.zeros_like(values)
    np.add.at(gradient, state, residual / len(state))
    return float(np.mean(residual**2) / 2), gradient


def sample_batch(logits, values, count, slip, gamma, decay, rng):
    horizon = len(values) // 5
    policy = softmax(logits)
    episodes = []
    for _ in range(count):
        position = START
        episode = []
        for time in range(horizon):
            state = time * 5 + position
            action = int(rng.choice(2, p=policy[state]))
            executed = 1 - action if rng.random() < slip else action
            following, reward, terminal = transition(position, executed, time, horizon)
            next_value = 0.0 if terminal else values[(time + 1) * 5 + following]
            episode.append((state, action, executed, following, reward, terminal, values[state], next_value))
            position = following
            if terminal:
                break
        episodes.append(episode)
    columns = list(zip(*(step for episode in episodes for step in episode)))
    state, action, executed, following = (np.array(column, dtype=int) for column in columns[:4])
    rewards, terminal, estimates, next_values = (np.array(column) for column in columns[4:])
    delta, advantages = gae(rewards, estimates, next_values, terminal, gamma, decay)
    return {
        "state": state, "action": action, "executed": executed, "following": following,
        "rewards": rewards, "terminal": terminal, "estimates": estimates, "next_values": next_values,
        "delta": delta, "advantages": advantages, "targets": estimates + advantages,
        "old_prob": policy[state, action], "first_length": len(episodes[0]),
        "mean_return": float(sum(rewards) / count),
    }


def expected_return(logits, slip, gamma):
    """对已知评估环境精确求策略期望。该计算不参与训练。"""
    horizon = len(logits) // 5
    policy = softmax(logits).reshape(horizon, 5, 2)
    future = np.zeros(5)
    for time in range(horizon - 1, -1, -1):
        values = np.zeros(5)
        for position in range(1, 4):
            for action in range(2):
                following, reward, terminal = transition(position, action, time, horizon)
                probability = (1 - slip) * policy[time, position, action] + slip * policy[time, position, 1 - action]
                values[position] += probability * (reward + (0 if terminal else gamma * future[following]))
        future = values
    return float(future[START])


def run(params, trace):
    horizon = params["horizon"]
    slip = params["slip"]
    gamma = params["gamma"]
    logits = np.zeros((horizon * 5, 2))
    values = np.zeros(horizon * 5)
    history = [expected_return(logits, slip, gamma)]
    prior_policy = softmax(logits)
    round_index = 0
    updates = 0
    sample_state = START

    def maps():
        policy = softmax(logits)
        time, position = divmod(sample_state, 5)
        offset = time * 5
        agent = ["empty", "empty", "empty", "empty", "goal"]
        agent[0] = "wall"
        agent[position] = "active"
        return [
            view("line", "策略的期望折扣收益", series=[{"name": "精确环境评估", "points": list(enumerate(history))}], xLabel="更新次数", yLabel="收益"),
            view("grid", "五格走廊 · 左端陷阱，右端目标", cells=[agent]),
            view("bars", "起点的动作概率", values=policy[START], labels=list(ACTIONS)),
            view("table", f"t = {time} 的策略与价值", columns=["位置", "初始 P(右)", "当前 P(右)", "Critic V"],
                 rows=[[CELLS[i], float(prior_policy[i + offset, 1]), float(policy[i + offset, 1]), float(values[i + offset])] for i in range(1, 4)]),
        ]

    trace.emit("初始化 Actor-Critic", "策略均匀随机，价值初始为 0。Actor 与 Critic 使用各自的时刻 × 位置参数表。", {
        "policy": prior_policy, "value": values, "views": maps(),
    }, {"期望折扣收益": history[-1], "策略更新": updates})
    for round_index in range(1, params["rounds"] + 1):
        trace.check()
        batch = sample_batch(
            logits, values, params["episodes"], slip, gamma, params["gae_lambda"], trace.rng,
        )
        first = batch["first_length"]
        sample_state = int(batch["state"][0])
        rollout_rows = [
            [i, CELLS[s % 5], ACTIONS[a], ACTIONS[e], CELLS[n], float(r), "是" if done else "否"]
            for i, (s, a, e, n, r, done) in enumerate(zip(
                batch["state"][:first], batch["action"][:first], batch["executed"][:first],
                batch["following"][:first], batch["rewards"][:first], batch["terminal"][:first],
            ))
        ]
        round_metrics = {
            "训练轮次": round_index, "采样转移数": len(batch["state"]), "采样平均回报": batch["mean_return"],
        }
        trace.emit("采样轨迹", "以冻结的旧策略采样完整回合。示例展示该批的第 1 条轨迹。", {
            "round": round_index, "trajectory": rollout_rows,
            "views": [
                view("table", "轨迹：状态、动作、环境转移", columns=["t", "状态", "采样动作", "实际动作", "下一状态", "Reward", "终止"], rows=rollout_rows),
                *maps(),
            ],
        }, round_metrics)
        advantage_rows = [
            [i, *[float(batch[key][i]) for key in ("rewards", "estimates", "next_values", "delta", "advantages", "targets")]]
            for i in range(first)
        ]
        trace.emit("反向估计 GAE", "从回合末尾回推 TD 残差和 Advantage，冻结这一批的 Advantage 与价值目标。", {
            "advantages": batch["advantages"][:first], "value_targets": batch["targets"][:first],
            "views": [
                view("table", "首条轨迹的 Advantage", columns=["t", "Reward", "旧 V", "下一 V", "TD 残差 δ", "Advantage", "V 训练目标"], rows=advantage_rows),
                *maps(),
            ],
        }, {**round_metrics, "优势均值": float(batch["advantages"].mean())})
        for epoch in range(1, params["epochs"] + 1):
            objective, actor_grad, ratios, raw, bounded, terms, flat = ppo_gradient(
                logits, batch["state"], batch["action"], batch["old_prob"], batch["advantages"], params["clip"],
            )
            critic_loss, critic_grad = value_gradient(values, batch["state"], batch["targets"])
            before = softmax(logits[START]).copy()
            logits += params["actor_rate"] * actor_grad
            values -= params["critic_rate"] * critic_grad
            history.append(expected_return(logits, slip, gamma))
            updates += 1
            first_probs = softmax(logits[batch["state"][:first]], axis=1)
            updated_prob = first_probs[np.arange(first), batch["action"][:first]]
            updated_ratios = updated_prob / batch["old_prob"][:first]
            clip_low, clip_high = 1-params["clip"], 1+params["clip"]
            sample_state = int(batch["state"][min(epoch - 1, first - 1)])
            step_rows = [
                [i, float(batch["old_prob"][i]), float(batch["old_prob"][i] * ratios[i]), float(ratios[i]), float(batch["advantages"][i]), float(raw[i]),
                 float(bounded[i]), float(terms[i]), float(updated_ratios[i]), "零优势" if batch["advantages"][i] == 0 else "平坦" if flat[i] else "生效"]
                for i in range(first)
            ]
            step_metrics = {
                **round_metrics, "Epoch": epoch, "策略更新": updates, "PPO 目标（更新前）": objective,
                "Critic MSE ÷ 2（更新前）": critic_loss, "目标裁剪比例": float(flat.mean()),
                "Actor 梯度范数": float(np.linalg.norm(actor_grad)), "期望折扣收益": history[-1],
                "首条轨迹更新后区间外占比": float(np.mean((updated_ratios < clip_low) | (updated_ratios > clip_high))),
                "起点向右概率": float(softmax(logits[START])[1]),
            }
            trace.emit("Actor-Critic 更新", f"复用旧策略数据做第 {epoch} 次全批更新。表中同时列出本次更新前的裁剪目标与更新后的实际概率比。", {
                "actor_gradient_start": actor_grad[START], "critic_gradient_start": critic_grad[START],
                "policy_start_before": before, "policy_start_after": softmax(logits[START]),
                "first_ratios_before": ratios[:first], "first_ratios_after": updated_ratios, "clip_band": [clip_low, clip_high],
                "views": [
                    view("table", "首条轨迹 · 裁剪目标与更新后比值",
                         columns=["t", "旧 P(a)", "当前 P(a)", "Ratio", "A", "ρA", "Clip × A", "取较小项", "更新后 Ratio", "代理梯度"], rows=step_rows),
                    *maps(),
                ],
            }, step_metrics, event_type="policy_update")
    metrics = {
        **step_metrics, "初始期望折扣收益": history[0],
        "期望无折扣回报": expected_return(logits, slip, 1),
    }
    trace.emit("训练完成", "期望回报由已知环境精确评估，采样平均回报来自最近一批实际轨迹。", {
        "policy": softmax(logits), "value": values, "views": maps(),
    }, metrics, event_type="complete")
    return {
        "policy": softmax(logits), "initial_policy": prior_policy, "value": values,
        "expected_return_history": history, "metrics": metrics,
    }


EXHIBITS = [Exhibit(
    "ppo", "post-training", "PPO", "Proximal Policy Optimization",
    "在有限步走廊上采样轨迹，逐步检查 GAE、概率比值、裁剪目标和 Actor-Critic 更新。",
    "高级", ["RL", "强化学习", "Actor-Critic", "GAE", "PPO-Clip"], [
        Param("rounds", "采样轮次", "integer", 14, "每轮重新冻结策略并采样。", 1, 30, 1),
        Param("episodes", "每轮回合数", "integer", 24, "完整采集的回合数。批均值用全部样本。", 4, 64, 1),
        Param("horizon", "回合最大步数", "integer", 6, "到达终点、陷阱或步数上限即结束。", 2, 8, 1),
        Param("epochs", "每批训练 Epoch", "integer", 4, "每次重用整批数据，同时更新 Actor 和 Critic。", 1, 8, 1),
        Param("actor_rate", "Actor 学习率", "number", 1.2, "Actor 对裁剪目标做梯度上升。", 0.01, 6, 0.01),
        Param("critic_rate", "Critic 学习率", "number", 0.8, "Critic 对均方误差的一半做梯度下降。", 0.01, 3, 0.01),
        Param("clip", "Clip Range", "number", 0.2, "限制代理目标中策略改进方向上的概率比值贡献。", 0.02, 0.6, 0.01),
        Param("gamma", "Gamma", "number", 0.95, "控制未来奖励的折扣。", 0, 1, 0.01),
        Param("gae_lambda", "GAE Lambda", "number", 0.9, "控制多步 TD 残差的累积。", 0, 1, 0.01),
        Param("slip", "反向滑步概率", "number", 0.05, "环境以此概率执行与采样相反的动作。", 0, 0.45, 0.01),
    ], run, {
        "收紧裁剪": {"clip": 0.06, "actor_rate": 2.4},
        "只重视即时奖励": {"gamma": 0, "gae_lambda": 0.9},
        "高噪声环境": {"slip": 0.35, "episodes": 32},
    }, "clip", "line",
)]
