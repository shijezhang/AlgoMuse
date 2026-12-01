from itertools import combinations

import numpy as np
import pytest

from app.algorithms import dynamic_programming as dp
from app.algorithms import graph_search as graph
from app.core import InputError, Trace


def run(module, **params):
    exhibit = module.EXHIBITS[0]
    trace = Trace(42)
    result = exhibit.run(exhibit.config(params), trace)
    return result, trace.events


@pytest.mark.parametrize("method", graph.METHODS)
def test_search_respects_walls_and_cost_on_returned_path(method):
    result, events = run(graph, method=method, map="S 9 9 G\n. # . .\n. . 0 .")
    assert result["found"]
    path = result["path"]
    assert path[0] == (0, 0) and path[-1] == (0, 3)
    cells = ["S99G", ".#..", "..0."]
    assert all(cells[r][c] != "#" for r, c in path)
    assert all(abs(r - s) + abs(c - d) == 1 for (r, c), (s, d) in zip(path, path[1:]))
    assert len(set(path)) == len(path)
    expected_cost = sum(int(cells[r][c]) if cells[r][c].isdigit() else 1 for r, c in path[1:])
    assert result["steps"] == len(path) - 1
    assert result["weight"] == expected_cost
    assert result["metrics"]["已访问节点"] == len(result["visited"])
    assert events[-1]["event_type"] == "complete"


@pytest.mark.parametrize("method", graph.METHODS)
def test_search_unreachable(method):
    result, events = run(graph, method=method, map=graph.BLOCKED_MAP)
    assert result["found"] is False
    assert result["path"] == []
    assert result["weight"] is None and result["steps"] is None
    assert events[-1]["phase"] == "目标不可达"


def test_weighted_search_distinguishes_shortest_and_cheapest():
    bfs, _ = run(graph, method="bfs", map=graph.ZERO_MAP)
    dijkstra, _ = run(graph, method="dijkstra", map=graph.ZERO_MAP)
    astar, frames = run(graph, method="astar", map=graph.ZERO_MAP)
    assert bfs["steps"] == 4 and bfs["weight"] == 28
    assert dijkstra["steps"] == 6 and dijkstra["weight"] == 1
    assert astar["weight"] == dijkstra["weight"]
    assert frames[0]["state"]["views"][1]["rows"][0][2] == 0


def reference_distance(grid, unweighted=False):
    # 直接松弛所有边直到不再变化，避免复用待探索队列与启发式。
    rows = grid.splitlines()
    locations = [(r, c) for r, row in enumerate(rows) for c, value in enumerate(row) if value != "#"]
    start = next((r, c) for r, c in locations if rows[r][c] == "S")
    end = next((r, c) for r, c in locations if rows[r][c] == "G")
    distance = {node: float("inf") for node in locations}
    distance[start] = 0
    for _ in locations:
        changed = False
        for r, c in locations:
            for i, j in locations:
                if abs(r - i) + abs(c - j) == 1:
                    value = rows[i][j]
                    cost = 1 if unweighted or not value.isdigit() else int(value)
                    lower = distance[r, c] + cost
                    if lower < distance[i, j]:
                        distance[i, j] = lower
                        changed = True
        if not changed:
            break
    return None if distance[end] == float("inf") else distance[end]


def test_search_optimality_against_independent_relaxation():
    rng = np.random.default_rng(125)
    for _ in range(16):
        samples = rng.choice(list("..###00123456789"), size=(5, 6))
        samples[0, 0], samples[-1, -1] = "S", "G"
        grid = "\n".join("".join(row) for row in samples)
        cost = reference_distance(grid)
        for method in ("astar", "dijkstra"):
            result, _ = run(graph, method=method, map=grid)
            assert result["weight"] == cost, grid
        bfs, _ = run(graph, method="bfs", map=grid)
        assert bfs["steps"] == reference_distance(grid, unweighted=True), grid


@pytest.mark.parametrize("grid", ["S.G\n..", "S.-\n..G", "S..\n...", "SSG", ""])
def test_search_rejects_invalid_map(grid):
    with pytest.raises(InputError):
        run(graph, map=grid)


@pytest.mark.parametrize("method", dp.METHODS)
@pytest.mark.parametrize("capacity", [0, 3, 9, 16])
def test_knapsack_against_exhaustive_subsets(method, capacity):
    weights = [2, 3, 7, 4, 6, 1]
    values = [3, 6, 12, 7, -4, 2]
    result, events = run(
        dp, method=method, capacity=capacity,
        weights=" ".join(map(str, weights)), values=" ".join(map(str, values)),
    )
    valid_scores = [
        sum(values[i] for i in subset)
        for n in range(len(weights) + 1) for subset in combinations(range(len(weights)), n)
        if sum(weights[i] for i in subset) <= capacity
    ]
    assert result["value"] == max(valid_scores)
    solution = [i - 1 for i in result["solution"]]
    assert sum(values[i] for i in solution) == result["value"]
    assert sum(weights[i] for i in solution) <= capacity
    assert len(solution) == len(set(solution))
    assert events[-1]["event_type"] == "complete"


def subsequences(value):
    return {"".join(value[i] for i in ids) for n in range(len(value) + 1) for ids in combinations(range(len(value)), n)}


@pytest.mark.parametrize("method", dp.METHODS)
@pytest.mark.parametrize("left,right", [("ABCBDAB", "BDCABA"), ("ABCDE", "FGHIJ"), ("你我你", "我你我"), ("", "ABC")])
def test_lcs_against_exhaustive_subsequences(method, left, right):
    result, _ = run(dp, problem="lcs", method=method, left=left, right=right)
    common = subsequences(left) & subsequences(right)
    assert result["solution"] in common
    assert result["value"] == len(result["solution"]) == max(map(len, common))


def test_dp_trace_fills_in_dependency_order_and_recursion_revisits_states():
    result, frames = run(dp, problem="lcs", left="ABCDE", right="FGHIJ")
    assert result["metrics"]["计算次数"] == 25
    table = frames[0]["state"]["views"][0]["values"]
    assert table[1][1] is None
    for frame in frames:
        if frame["phase"] == "计算状态":
            row, col = frame["state"]["cell"]
            assert all(table[r][c] is not None for r, c in frame["state"]["dependencies"])
            assert table[row][col] is None
            table = frame["state"]["views"][0]["values"]
            assert table[row][col] == 0
    recursive, frames = run(dp, problem="lcs", method="recursive", left="ABCDE", right="FGHIJ")
    assert recursive["value"] == result["value"]
    assert recursive["metrics"]["计算次数"] == 503
    assert len(frames) < recursive["metrics"]["计算次数"]


@pytest.mark.parametrize("changes", [
    {"weights": "0 1", "values": "2 3"}, {"weights": "2 3", "values": "4"},
    {"problem": "lcs", "method": "recursive", "left": "ABCDEFGHIJ"},
])
def test_dp_rejects_mismatched_arrays_or_unbounded_recursion(changes):
    with pytest.raises(InputError):
        run(dp, **changes)
