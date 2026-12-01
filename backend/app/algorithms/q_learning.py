"""Tabular Q-learning with a bounded deterministic GridWorld."""

import numpy as np

from ..core import Exhibit, InputError, Param, view

DEFAULT = "S....\n.###.\n...#.\n.#...\n...#G"
ACTIONS = [(0, 1, "→"), (1, 0, "↓"), (0, -1, "←"), (-1, 0, "↑")]


def parse_map(text):
    rows = ["".join(line.split()) for line in text.splitlines() if line.strip()]
    if not 2 <= len(rows) <= 8 or not 2 <= len(rows[0]) <= 8 or any(len(row) != len(rows[0]) for row in rows):
        raise InputError("地图需要 2–8 行、2–8 列的矩形。")
    flat = "".join(rows)
    if set(flat) - set("S.G#") or flat.count("S") != 1 or flat.count("G") != 1:
        raise InputError("地图只接受 S、G、# 和 .，且 S、G 各出现一次。")
    return rows, divmod(flat.index("S"), len(rows[0])), divmod(flat.index("G"), len(rows[0]))


def transition(rows, state, action, step_reward, wall_reward, goal_reward):
    dr, dc, _ = ACTIONS[action]
    r, c = state
    dest = (r+dr, c+dc)
    nr, nc = dest
    if not (0 <= nr < len(rows) and 0 <= nc < len(rows[0])) or rows[nr][nc] == "#":
        return state, wall_reward, False
    terminal = rows[nr][nc] == "G"
    return dest, goal_reward if terminal else step_reward, terminal


def bellman(old_q, reward, next_best, terminal, alpha, gamma):
    target = reward + (0 if terminal else gamma * next_best)
    return target, old_q + alpha * (target - old_q)


def run(params, trace):
    rows, start, goal = parse_map(params["map"])
    q = np.zeros((len(rows), len(rows[0]), 4))
    reward_args = [params[key] for key in ("step_reward", "wall_reward", "goal_reward")]
    episodes, horizon, epsilon = (params[key] for key in ("episodes", "horizon", "epsilon"))
    alpha, gamma, mode = (params[key] for key in ("alpha", "gamma", "exploration"))
    states = [(r, c) for r, row in enumerate(rows) for c, char in enumerate(row) if char not in "#G"]
    updates, returns, successes = [], [], []
    cumulative, success_rate, rolling = [], [], []
    planned = set(np.linspace(1, episodes, min(18, episodes), dtype=int))

    def board(state, visited=None):
        cells = []
        labels = []
        weights = q.max(axis=2)
        for r, row in enumerate(rows):
            cells.append([])
            labels.append([])
            for c, char in enumerate(row):
                pos = (r, c)
                kind = {"#": "wall", "S": "start", "G": "goal", ".": "empty"}[char]
                if state == pos:
                    kind = "active"
                elif visited and pos in visited and kind == "empty":
                    kind = "path"
                cells[-1].append(kind)
                labels[-1].append(ACTIONS[int(q[pos].argmax())][2] if char == "." and kind == "empty" and np.any(q[pos]) else None)
        return view("grid", "GridWorld 与贪心策略", cells=cells, weights=weights, labels=labels, weightLabel="最大 Q")

    def q_table(active=None):
        selection = [[states.index(active[0]), active[1]]] if active else []
        return view("matrix", "Q-Table · 各状态与动作", rows=[f"{r+1},{c+1}" for r,c in states],
                    columns=[a[2] for a in ACTIONS], values=[q[pos] for pos in states], active=selection)

    def training():
        return view("line", "训练回报 · 最近 20 回合均值", xLabel="回合", yLabel="回报", series=[
            {"name": "滚动平均回报", "points": list(zip(range(1,len(rolling)+1), rolling))},
        ])

    def summary():
        return view("line", "训练成功率 · 累计", xLabel="回合", yLabel="成功率", series=[
            {"name": "成功率", "points": list(zip(range(1,len(success_rate)+1), success_rate))},
        ])

    def total_curve():
        return view("line", "训练累计回报", xLabel="回合", yLabel="总回报", series=[
            {"name": "累计 Reward", "points": list(zip(range(1,len(cumulative)+1), cumulative))},
        ])

    trace.emit("初始化 GridWorld", "Q-Table 从零开始。合法移动、撞墙、到达终点的奖励可以分别调整。", {
        "start": start, "goal": goal, "views": [board(start), q_table()],
    }, {"训练回合": 0})

    total_return = total_success = 0
    for ep in range(1, episodes+1):
        trace.check()
        exploration = 0 if mode == "greedy" else epsilon if mode == "fixed" else epsilon * (episodes-ep+1)/episodes
        state, visited, score = start, {start}, 0
        terminal = False
        for step in range(horizon):
            explore = trace.rng.random() < exploration
            if explore:
                action = int(trace.rng.integers(4))
            else:
                best = np.flatnonzero(q[state] == q[state].max())
                action = int(best[trace.rng.integers(len(best))])
            dest, reward, terminal = transition(rows, state, action, *reward_args)
            old, next_best = q[state][action], q[dest].max()
            target, updated = bellman(old, reward, next_best, terminal, alpha, gamma)
            q[state][action] = updated
            score += reward
            visited.add(dest)
            if ep == 1 and step < 24:
                update = dict(state=state, action=action, next_state=dest, reward=reward, terminal=terminal, explore=explore,
                              old=old, next_best=next_best, target=target, updated=updated)
                updates.append(update)
                trace.emit("Bellman 更新", f"动作 {ACTIONS[action][2]}，奖励 {reward:g}。"
                           + ("终点的后继价值为 0。" if terminal else f"后继最大 Q 为 {next_best:.4g}。"), {
                    **update, "views": [board(dest, visited), q_table((state, action)), view(
                        "table", "单步 Bellman 计算", columns=["旧 Q", "奖励 r", "后继最大 Q", "目标", "新 Q"],
                        rows=[[old, reward, 0 if terminal else next_best, target, updated]],
                    )],
                }, {"回合": ep, "回合内步数": step+1, "当前回报": score}, event_type="bellman_update")
            state = dest
            if terminal:
                break
        successes.append(terminal)
        returns.append(score)
        total_return += score
        total_success += terminal
        cumulative.append(total_return)
        success_rate.append(total_success/ep)
        rolling.append(sum(returns[max(0, ep-20):ep])/min(ep, 20))
        if ep in planned:
            trace.emit("训练检查点", f"已完成 {ep} 个回合，策略箭头来自当前 Q-Table。", {
                "episode": ep, "epsilon": exploration, "views": [training(), summary(), board(state), q_table()],
            }, {"训练回合": ep, "累计 Reward": total_return, "累计成功率": success_rate[-1],
                "最近 20 回合平均回报": rolling[-1]}, event_type="training_checkpoint")

    state, route, rollout_reward = start, [start], 0
    for _ in range(horizon):
        # Fixed tie order makes the final rollout easy to replay.
        dest, reward, terminal = transition(rows, state, int(q[state].argmax()), *reward_args)
        rollout_reward += reward
        route.append(dest)
        state = dest
        if terminal:
            break
    metrics = {"训练回合": episodes, "累计 Reward": cumulative[-1], "累计成功率": success_rate[-1],
               "最近 20 回合平均回报": rolling[-1], "贪心评估到达终点": terminal, "贪心评估回报": rollout_reward}
    trace.emit("贪心策略评估", "冻结学习结果，从起点按最大 Q 选择动作，直到抵达终点或用完同一回合步数。", {
        "route": route, "views": [training(), summary(), total_curve(), board(state, set(route)), q_table()],
    }, metrics, event_type="complete")
    return {"q_table": q, "returns": returns, "successes": successes, "first_updates": updates,
            "evaluation_route": route, "metrics": metrics}


EXHIBITS = [Exhibit(
    "q-learning", "post-training", "Q-Learning", "Tabular Q-Learning",
    "在可编辑的 GridWorld 中观察探索、Bellman 更新和最终策略。", "进阶",
    ["强化学习", "GridWorld", "Q-Table", "Bellman", "ε-greedy"],
    [
        Param("map", "GridWorld 地图", "grid", DEFAULT, "S 起点、G 终点、# 障碍、. 空地。最大 8×8。", options={"weight": "false"}),
        Param("alpha", "Learning Rate", "number", .35, "新目标对旧 Q 值的更新幅度。", .001, 1, .01),
        Param("gamma", "Gamma", "number", .92, "折扣未来奖励；终点后继价值为 0。", 0, 1, .01),
        Param("epsilon", "Epsilon", "number", .3, "训练中随机探索的初始概率。", 0, 1, .01),
        Param("exploration", "探索策略", "select", "decay", "相同条件下可比较探索带来的影响。",
              options={"fixed": "固定 ε", "decay": "线性衰减 ε", "greedy": "Greedy（并列随机）"}),
        Param("episodes", "训练轮数", "integer", 300, "每轮从起点重新开始。", 1, 1200),
        Param("horizon", "回合步数上限", "integer", 35, "超过后截断该回合，不清空后继估值。", 1, 100),
        Param("step_reward", "移动奖励", "number", -.1, "进入空地或起点时的奖励。", -20, 20, .05),
        Param("wall_reward", "撞墙奖励", "number", -.5, "尝试离开边界或进入障碍时原地停留。", -20, 20, .1),
        Param("goal_reward", "终点奖励", "number", 5., "到达终点时的奖励。", -20, 50, .5),
    ], run, {"固定探索": {"exploration": "fixed"}, "奖励稀疏": {"step_reward": 0, "wall_reward": 0}},
    compare_key="gamma", compare_options=('exploration', 'step_reward', 'wall_reward', 'goal_reward', 'alpha', 'epsilon'), preview="line",
)]
