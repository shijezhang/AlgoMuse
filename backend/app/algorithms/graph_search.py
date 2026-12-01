"""在四邻接网格上执行无权和加权搜索。"""

from collections import deque
from heapq import heappop, heappush

from ..core import Exhibit, InputError, Param, view


METHODS = {"bfs": "BFS 广度优先", "dfs": "DFS 深度优先", "dijkstra": "Dijkstra", "astar": "A*"}
DEFAULT_MAP = """............
.S.99999.G..
...###......
.#..#.......
.#.....#....
....#.......
............"""
BLOCKED_MAP = """S..#...
...#.G.
...#...
...#..."""
ZERO_MAP = """S999G
00000
....."""
DIRECTIONS = ((0, 1), (1, 0), (0, -1), (-1, 0))


def parse_grid(text):
    rows = ["".join(line.split()) for line in text.splitlines() if line.strip()]
    if not rows or len(rows) > 14 or len(rows[0]) > 16 or len({len(row) for row in rows}) != 1:
        raise InputError("请输入最多 14 行 × 16 列的矩形网格。")
    start, goal = [], []
    weights = []
    for i, row in enumerate(rows):
        costs = []
        for j, cell in enumerate(row):
            if cell not in "#.SG0123456789":
                raise InputError(f"网格第 {i + 1} 行第 {j + 1} 列字符无效。请使用 #、.、S、G 或数字 0–9。")
            if cell == "S":
                start.append((i, j))
            elif cell == "G":
                goal.append((i, j))
            costs.append(None if cell == "#" else int(cell) if cell.isdecimal() else 1)
        weights.append(costs)
    if len(start) != 1 or len(goal) != 1:
        raise InputError("网格必须恰好包含一个起点 S 和一个终点 G。")
    return weights, start[0], goal[0]


def neighbors(weights, node):
    for dr, dc in DIRECTIONS:
        r, c = node[0] + dr, node[1] + dc
        if 0 <= r < len(weights) and 0 <= c < len(weights[0]) and weights[r][c] is not None:
            yield (r, c), weights[r][c]


def run(params, trace):
    method = params["method"]
    weights, start, goal = parse_grid(params["map"])
    weighted = method in {"astar", "dijkstra"}
    min_cost = min(cost for row in weights for cost in row if cost is not None)

    def heuristic(node):
        # 使用最小可通行代价为曼哈顿距离定标，允许存在零代价边。
        return min_cost * (abs(node[0] - goal[0]) + abs(node[1] - goal[1])) if method == "astar" else 0

    pending = deque([start])
    heap = [(heuristic(start), 0, start)]
    frontier = {start}
    closed = set()
    predecessor = {start: None}
    score = {start: 0}
    visit_order = []
    path = []
    current = None

    def metrics():
        return {
            "已访问节点": len(visit_order), "待探索节点": len(frontier),
            "路线步数": len(path) - 1 if path else "未找到",
            "地形代价": sum(weights[r][c] for r, c in path[1:]) if path else "未找到",
        }

    def state(new=()):
        cells = [["wall" if cost is None else "empty" for cost in row] for row in weights]
        for nodes, symbol in ((closed, "visited"), (frontier, "frontier"), (path, "path")):
            for r, c in nodes:
                cells[r][c] = symbol
        if current is not None:
            r, c = current
            cells[r][c] = "active"
        cells[start[0]][start[1]] = "start"
        cells[goal[0]][goal[1]] = "goal"
        variable_rows = [
            [f"({r}, {c})", score[(r, c)], heuristic((r, c)), score[(r, c)] + heuristic((r, c))]
            for r, c in new
        ]
        views = [view("grid", "搜索网格", cells=cells, weights=weights)]
        if variable_rows:
            views.append(view("table", "本轮加入或更新的候选", columns=[
                "坐标（行, 列）", "累计代价 g" if weighted else "步数", "启发值 h", "优先级 g + h" if weighted else "深度",
            ], rows=variable_rows))
        return {
            "current": current, "frontier": sorted(frontier), "visited": visit_order, "path": path,
            "start": start, "goal": goal, "views": views,
        }

    trace.emit("初始化", f"使用 {METHODS[method]} 从坐标 {start} 出发。", state([start]), metrics())
    while frontier:
        trace.check()
        if weighted:
            _, queued_score, current = heappop(heap)
            if current in closed or queued_score != score[current]:
                continue
        else:
            current = pending.popleft() if method == "bfs" else pending.pop()
        frontier.remove(current)
        closed.add(current)
        visit_order.append(current)
        if current == goal:
            trace.emit("到达目标", "取出终点，开始沿前驱链恢复路线。", state(), metrics())
            break

        candidates = list(neighbors(weights, current))
        if method == "dfs":
            candidates.reverse()
        new = []
        for following, cost in candidates:
            tentative = score[current] + (cost if weighted else 1)
            if weighted:
                if following in closed or tentative >= score.get(following, float("inf")):
                    continue
                heappush(heap, (tentative + heuristic(following), tentative, following))
            else:
                if following in predecessor:
                    continue
                pending.append(following)
            predecessor[following] = current
            score[following] = tentative
            frontier.add(following)
            new.append(following)
        trace.emit("扩展节点", f"探索坐标 {current} 的四邻域，加入或更新 {len(new)} 个候选。", state(new), metrics())

    found = goal in closed
    if found:
        node = goal
        while node is not None:
            path.insert(0, node)
            node = predecessor[node]
            if node is not None:
                trace.emit("回溯路线", "沿前驱链向起点追踪。途中指标只计入已恢复的路线。", state(), metrics())
    current = None
    phase = "找到路线" if found else "目标不可达"
    explanation = "路线已恢复。地形代价为进入沿途各格的权重之和。" if found else "候选集合为空，无法在当前地图上到达终点。"
    trace.emit(phase, explanation, state(), metrics(), event_type="complete")
    return {
        "found": found, "path": path, "weight": metrics()["地形代价"] if found else None,
        "steps": len(path) - 1 if found else None, "visited": visit_order, "metrics": metrics(),
    }


EXHIBITS = [Exhibit(
    "graph-search", "classical", "图搜索算法对比", "Graph Search",
    "编辑障碍和地形代价，比较 BFS、DFS、Dijkstra 与 A* 如何扩展候选并恢复路线。",
    "入门", ["BFS", "DFS", "Dijkstra", "A*", "最短路", "图"], [
        Param("method", "搜索算法", "select", "astar", "BFS 按步数优化，Dijkstra 和 A* 按地形代价优化。DFS 搜索任一路线。", options=METHODS),
        Param("map", "网格地图", "grid", DEFAULT_MAP, "每格输入 #（墙）、.（权重 1）、S（起点）、G（终点）或 0–9（地形权重）。"),
    ], run, {
        "短路与低代价路线": {"map": DEFAULT_MAP, "method": "astar"},
        "目标被阻隔": {"map": BLOCKED_MAP, "method": "bfs"},
        "零代价格子": {"map": ZERO_MAP, "method": "dijkstra"},
    }, "method", "grid",
)]
