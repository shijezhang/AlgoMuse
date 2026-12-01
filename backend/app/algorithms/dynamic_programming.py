"""用相同输入比较朴素递归与自底向上的状态表。"""

from ..core import Exhibit, InputError, Param, numbers, view


PROBLEMS = {"knapsack": "0-1 背包", "lcs": "最长公共子序列（LCS）"}
METHODS = {"dp": "动态规划", "recursive": "朴素递归"}


def knapsack_rule(table, weights, values, i, capacity):
    weight = weights[i - 1]
    skip = table[i - 1][capacity]
    if weight > capacity:
        return skip, [(i - 1, capacity)], "当前物品过重，沿用不选时的收益。"
    take = table[i - 1][capacity - weight] + values[i - 1]
    return max(skip, take), [(i - 1, capacity), (i - 1, capacity - weight)], (
        f"跳过时收益为 {skip}，放入时收益为 {take}，取较大值。"
    )


def lcs_rule(table, left, right, i, j):
    if left[i - 1] == right[j - 1]:
        return 1 + table[i - 1][j - 1], [(i - 1, j - 1)], f"两个前缀末尾同为「{left[i - 1]}」，沿对角线增加 1。"
    up, previous = table[i - 1][j], table[i][j - 1]
    return max(up, previous), [(i - 1, j), (i, j - 1)], f"末尾不同，取上方 {up} 和左侧 {previous} 中较大值。"


def dynamic(problem, left, right, capacity, trace):
    n = len(left)
    m = capacity if problem == "knapsack" else len(right)
    table = [[None] * (m + 1) for _ in range(n + 1)]
    table[0] = [0] * (m + 1)
    for row in table:
        row[0] = 0

    if problem == "knapsack":
        labels = ["∅", *[f"#{i + 1}（{weight} / {value}）" for i, (weight, value) in enumerate(zip(left, right))]]
        columns = [str(j) for j in range(m + 1)]
        rule = knapsack_rule
        table_title = "行：已考虑物品（重量 / 收益） · 列：剩余容量上限"
    else:
        labels, columns = ["∅", *left], ["∅", *right]
        rule = lcs_rule
        table_title = "行列：两个序列的前缀"
    k = 0
    solution = []

    def state(current=(), dependencies=()):
        return {
            "cell": current or None, "dependencies": dependencies,
            "solution": solution,
            "views": [view("matrix", table_title, values=table, rows=labels, columns=columns, active=[
                *dependencies, *([current] if current else []),
            ])],
        }

    trace.emit("边界条件", "空前缀或容量为零时，状态值为 0。", state(), {"状态转移次数": k})
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            answer, dependencies, reason = rule(table, left, right, i, j)
            table[i][j] = answer
            k += 1
            trace.emit("计算状态", f"写入 dp[{i}][{j}] = {answer}。{reason}", state((i, j), dependencies), {
                "状态转移次数": k,
            })

    i, j = n, m
    while i > 0 and j > 0:
        current = (i, j)
        if problem == "knapsack":
            if table[i][j] > table[i - 1][j]:
                selected = i
                solution.insert(0, selected)
                j -= left[i - 1]
                reason = f"选择物品 #{selected}，向左减去它的重量 {left[i - 1]}。"
            else:
                reason = f"当前值与上方相同，跳过物品 #{i}。"
            i -= 1
        elif left[i - 1] == right[j - 1]:
            solution.insert(0, left[i - 1])
            reason = f"保留字符「{left[i - 1]}」，沿对角线回溯。"
            i, j = i - 1, j - 1
        elif table[i - 1][j] >= table[i][j - 1]:
            i -= 1
            reason = "上方状态不小于左侧状态，向上回溯。"
        else:
            j -= 1
            reason = "左侧状态更大，向左回溯。"
        trace.emit("回溯最优解", reason, state(current, [(i, j)]), {"状态转移次数": k})

    return table[n][m], solution, state((n, m)), {"计算次数": k, "次数口径": "非边界状态转移"}


def recursive(problem, left, right, capacity, trace):
    visited = 0
    calls = []
    stack = []
    sampled = []

    def state():
        return {"recent_calls": calls, "stack": stack, "views": [
            view("flow", "当前递归栈", items=[
                {"label": f"solve({i}, {j})", "detail": f"第 {depth + 1} 层", "active": depth == len(stack) - 1}
                for depth, (i, j) in enumerate(stack)
            ]),
            view("table", "抽样调用", columns=["调用序号", "前缀长度 i", "容量或前缀长度 j", "返回值"],
                 rows=sampled[-10:]),
        ]}

    def solve(i, j):
        nonlocal visited
        visited += 1
        call_id = visited
        stack.append((i, j))
        if call_id % 1024 == 0:
            trace.check()
        show = call_id <= 20 or call_id % 4096 == 0
        if show:
            calls.append((i, j))
            trace.emit("递归调用", f"求解状态 ({i}, {j})。每次到达都重新计算。", state(), {"调用次数": visited})
        if i == 0 or j == 0:
            result = (0, [])
        elif problem == "knapsack":
            result = solve(i - 1, j)
            if left[i - 1] <= j:
                score, selected = solve(i - 1, j - left[i - 1])
                score += right[i - 1]
                if score > result[0]:
                    result = score, [*selected, i]
        elif left[i - 1] == right[j - 1]:
            score, selected = solve(i - 1, j - 1)
            result = score + 1, [*selected, left[i - 1]]
        else:
            up, previous = solve(i - 1, j), solve(i, j - 1)
            result = up if up[0] >= previous[0] else previous
        if show:
            sampled.append([call_id, i, j, result[0]])
            trace.emit("递归返回", f"状态 ({i}, {j}) 返回 {result[0]}。", state(), {"调用次数": visited})
        stack.pop()
        return result

    end = capacity if problem == "knapsack" else len(right)
    optimal, solution = solve(len(left), end)
    return optimal, solution, state(), {"计算次数": visited, "次数口径": "全部递归调用（含边界）"}


def run(params, trace):
    problem = params["problem"]
    method = params["method"]
    capacity = params["capacity"]
    if problem == "knapsack":
        left = numbers(params["weights"], 12, integer=True, bound=30)
        right = numbers(params["values"], 12, integer=True, bound=99)
        if len(left) != len(right) or any(weight <= 0 for weight in left):
            raise InputError("重量与收益数量须相同，每个重量需为正整数。")
    else:
        left, right = params["left"], params["right"]
        limit = 18 if method == "dp" else 9
        if len(left) > limit or len(right) > limit:
            raise InputError(f"当前模式中，每个 LCS 序列最多 {limit} 个字符。")
    algo = dynamic if method == "dp" else recursive
    best, picks, state, metrics = algo(problem, left, right, capacity, trace)
    solution = picks if problem == "knapsack" else "".join(picks)
    metrics["最优值"] = best
    if problem == "knapsack":
        weight = sum(left[i - 1] for i in picks)
        metrics["已选重量"] = weight
        state["views"].append(view("tokens", "入选物品", items=[
            {"text": f"#{index} · 收益 {right[index - 1]}", "id": index} for index in picks
        ]))
        metrics["最优解"] = "、".join(f"#{i}" for i in picks) or "空背包"
    else:
        state["views"].append(view("tokens", "保留字符", items=[{"text": character} for character in picks]))
        metrics["最优解"] = solution or "空序列"
    trace.emit("完成", f"最优值为 {best}，可回退检查形成该解的状态。", {
        **state, "solution": solution,
    }, metrics, event_type="complete")
    return {"value": best, "solution": solution, "metrics": metrics}


EXHIBITS = [Exhibit(
    "dynamic-programming", "classical", "动态规划", "Dynamic Programming",
    "手动填查状态表，沿转移关系恢复背包方案或公共子序列，再观察相同输入的朴素递归。",
    "进阶", ["DP", "动态规划", "LCS", "背包", "回溯", "递归"], [
        Param("problem", "问题", "select", "knapsack", "切换背包与最长公共子序列。", options=PROBLEMS),
        Param("method", "求解方式", "select", "dp", "朴素递归会重复调用同一状态，轨迹抽样记录。", options=METHODS),
        Param("capacity", "背包容量", "integer", 8, "仅在 0-1 背包中生效。", 0, 25, 1),
        Param("weights", "物品重量", "text", "2, 3, 4, 5", "仅在背包中生效。以空格或逗号隔开，最多 12 项，每项为 1–30。"),
        Param("values", "物品收益", "text", "3, 4, 5, 8", "仅在背包中生效。与物品重量一一对应，允许负数。"),
        Param("left", "LCS 左序列", "text", "ABCBDAB", "仅在 LCS 中生效。动态规划最多 18 个字符，递归最多 9 个。"),
        Param("right", "LCS 右序列", "text", "BDCABA", "仅在 LCS 中生效。每个 Unicode 码点作为一个元素。"),
    ], run, {
        "选择背包方案": {"problem": "knapsack", "method": "dp"},
        "回溯公共子序列": {"problem": "lcs", "method": "dp"},
        "观察重复递归": {"problem": "lcs", "method": "recursive", "left": "ABCDE", "right": "FGHIJ"},
    }, "method", "matrix",
)]
