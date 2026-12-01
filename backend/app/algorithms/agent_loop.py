"""用受限规则和本地工具运行可复现的 Agent 教学任务。"""

from collections import deque
from math import isfinite
from operator import add, mul, sub, truediv

from ..core import Exhibit, Param, view


TASKS = {
    "visit": "整理参观计划",
    "budget": "计算费用",
    "lookup": "检索说明",
    "navigate": "寻找室内路线",
}
TOOL_NAMES = {"calculator": "计算器", "documents": "文档查询", "route": "路径规划", "tasks": "任务管理"}
PLANS = {
    "visit": ["documents", "calculator", "route", "tasks"],
    "budget": ["calculator"],
    "lookup": ["documents"],
    "navigate": ["route"],
}
STRATEGIES = {"fixed": "预先制定清单", "reactive": "根据观察选择参数"}
MEMORY_MODES = {"all": "累积观察", "latest": "只保留最近一条", "none": "不保留"}
OPERATIONS = {"+": add, "-": sub, "×": mul, "÷": truediv}
LOCATIONS = {"lobby": ("一楼入口", (0, 0)), "lab": ("实验室", (4, 5)), "desk": ("服务台", (0, 5))}
MAPS = {
    "open": ["......", ".###..", "...#..", ".#.#..", "...#.."],
    "blocked": ["....#.", "...##.", "...#..", ".#.#..", "...#.."],
}
DOCUMENTS = (
    {"title": "参观须知", "text": "团体参观从一楼入口出发，在实验室签到。",
     "unit_cost": 18, "origin": "lobby", "destination": "lab"},
    {"title": "亲子活动", "text": "亲子活动在服务台登记和领取手册。",
     "unit_cost": 12, "origin": "lobby", "destination": "desk"},
    {"title": "设施说明", "text": "服务台开放时间为 09:00–17:00。"},
)
PHASES = [
    ("task", "Task"), ("plan", "Plan"), ("action", "Action"), ("tool_call", "Tool Call"),
    ("observation", "Observation"), ("memory_update", "Memory Update"), ("termination", "Termination"),
]


class ToolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def calculate(left, operator, right):
    if operator == "÷" and right == 0:
        raise ToolError("division_by_zero", "除数为零。")
    value = OPERATIONS[operator](left, right)
    if not isfinite(value):
        raise ToolError("arithmetic_overflow", "计算结果超出有限浮点数范围。")
    return {"value": value, "expression": f"{left:g} {operator} {right:g}"}


def lookup(query):
    query = query.strip().casefold()
    if query:
        for document in DOCUMENTS:
            if query in (document["title"] + " " + document["text"]).casefold():
                return dict(document)
    raise ToolError("document_not_found", "固定文档集中没有匹配结果。")


def plan_route(origin, destination, map_name):
    layout = MAPS[map_name]
    start, goal = LOCATIONS[origin][1], LOCATIONS[destination][1]
    queue = deque([start])
    parents = {start: None}
    while queue:
        cell = queue.popleft()
        if cell == goal:
            break
        for dr, dc in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            row, col = cell[0] + dr, cell[1] + dc
            neighbor = (row, col)
            if 0 <= row < len(layout) and 0 <= col < len(layout[0]) and layout[row][col] != "#" and neighbor not in parents:
                parents[neighbor] = cell
                queue.append(neighbor)
    if goal not in parents:
        raise ToolError("no_route", "该地图上不存在可达路线。")
    path = []
    cell = goal
    while cell is not None:
        path.append(cell)
        cell = parents[cell]
    path.reverse()
    cells = [["wall" if tile == "#" else "empty" for tile in row] for row in layout]
    for row, col in path:
        cells[row][col] = "path"
    cells[start[0]][start[1]] = "start"
    if goal != start:
        cells[goal[0]][goal[1]] = "goal"
    return {"origin": LOCATIONS[origin][0], "destination": LOCATIONS[destination][0],
            "distance": len(path) - 1, "path": path, "cells": cells}


def invoke(tool, arguments, records):
    if tool == "calculator":
        return calculate(**arguments)
    if tool == "documents":
        return lookup(**arguments)
    if tool == "route":
        return plan_route(**arguments)
    record = {"id": len(records) + 1, **arguments}
    records.append(record)
    return record


def read_observation(tool, observations):
    return next((event["result"] for event in reversed(observations)
                 if event["tool"] == tool and event["ok"]), {})


def next_arguments(tool, params, observations):
    task = params["task"]
    reactive = params["strategy"] == "reactive"
    document = read_observation("documents", observations) if reactive else {}
    if tool == "documents":
        return {"query": params["query"]}, "在固定文档集中查找关键词。"
    if tool == "calculator":
        if task == "budget":
            return {"left": params["left"], "operator": params["operator"], "right": params["right"]}, "使用任务提供的两个数和运算符。"
        left = document.get("unit_cost", params["left"])
        reason = "采用文档中的单价。" if "unit_cost" in document else "采用任务给定的单价。"
        return {"left": left, "operator": "×", "right": params["right"]}, reason
    if tool == "route":
        origin = document.get("origin", params["origin"])
        destination = document.get("destination", params["destination"])
        reason = "采用已读文档的路线端点。" if "destination" in document else "采用任务给定的路线端点。"
        return {"origin": origin, "destination": destination, "map_name": params["map"]}, reason
    budget = read_observation("calculator", observations).get("value")
    route = read_observation("route", observations).get("distance")
    return {"title": "参观计划", "total_cost": budget, "walking_steps": route}, "汇总当前可访问的费用和路线结果。"


def observation_description(observation):
    if not observation["ok"]:
        return observation["message"]
    result = observation["result"]
    tool = observation["tool"]
    if tool == "calculator":
        return f"{result['expression']} = {result['value']:g}"
    if tool == "documents":
        return f"{result['title']} · {result['text']}"
    if tool == "route":
        return f"{result['origin']} 到 {result['destination']}，{result['distance']} 步"
    budget = result["total_cost"] if result["total_cost"] is not None else "未保留"
    walking = result["walking_steps"] if result["walking_steps"] is not None else "未保留"
    return f"已登记任务 {result['id']}，费用 {budget}，路线步数 {walking}"


def run(params, trace):
    task = params["task"]
    plan = PLANS[task]
    records = []
    memory = []
    transcript = []
    latest = None
    available = set(list(TOOL_NAMES)[:params["tools"]])
    attempts = 0
    succeeded = 0
    retries = 0
    phase_details = {"task": TASKS[task]}
    terminal = "completed"

    def metrics():
        return {"工具调用次数": attempts, "已完成动作": succeeded, "重试次数": retries, "保留观察": len(memory)}

    def state(phase, summary="", **extra):
        phase_details[phase] = summary
        items = [{"label": label, "detail": phase_details.get(key), "active": phase == key}
                 for key, label in PHASES]
        visuals = [view("flow", "Agent 执行循环", items=items)]
        if phase in {"action", "tool_call"}:
            visuals.append(view("table", "当前工具与参数", columns=["参数", "实际传入值"],
                                rows=[["工具", TOOL_NAMES[extra["tool"]]], *extra["arguments"].items()]))
        route = read_observation("route", transcript)
        if route:
            visuals.append(view("grid", "规划结果", cells=route["cells"]))
        visuals.append(view("table", "调用记录",
                            columns=["尝试", "工具", "状态", "返回内容"],
                            rows=[[item["attempt"], TOOL_NAMES[item["tool"]], "成功" if item["ok"] else item["code"], observation_description(item)]
                                  for item in transcript]))
        return {"task": task, "policy": params["strategy"], "memory": memory,
                "latest_observation": latest, "tool_records": records, **extra, "views": visuals}

    registered = [TOOL_NAMES[tool] for tool in TOOL_NAMES if tool in available]
    trace.emit("任务", "规则策略执行预定义的本地任务。", state("task", TASKS[task], registered_tools=registered), metrics(), event_type="task")
    plan_names = [TOOL_NAMES[tool] for tool in plan]
    trace.emit("制定计划", "按顺序推进任务，工具参数在每次执行前确定。",
               state("plan", " → ".join(plan_names), plan=plan, strategy=STRATEGIES[params["strategy"]]),
               metrics(), event_type="plan")

    for tool in plan:
        if attempts >= params["max_steps"]:
            terminal = "step_limit"
            break
        observations = [*memory]
        if latest and latest not in memory:
            observations.append(latest)
        arguments, reason = next_arguments(tool, params, observations)
        if params["strategy"] == "reactive":
            trace.emit("依据观察决策", reason, state("plan", f"{TOOL_NAMES[tool]} · {reason}", next_tool=tool),
                       metrics(), event_type="plan")
        remaining_retries = params["max_retries"]
        while True:
            trace.emit("选择动作", reason, state("action", TOOL_NAMES[tool], tool=tool, arguments=arguments),
                       metrics(), event_type="action")
            attempts += 1
            trace.emit("调用工具", f"调用 {TOOL_NAMES[tool]}，消耗一个执行步。",
                       state("tool_call", f"尝试 {attempts} · {TOOL_NAMES[tool]}", tool=tool, arguments=arguments),
                       metrics(), event_type="tool_call")
            observation = {"attempt": attempts, "tool": tool, "arguments": arguments}
            trial = None
            try:
                if tool not in available:
                    raise ToolError("tool_unavailable", "该工具未注册。增加可用工具数量后可执行。")
                trial = float(trace.rng.random())
                if trial < params["failure_probability"]:
                    raise ToolError("transient_failure", "本次种子抽样触发模拟工具异常，未写入任何数据。")
                observation.update(ok=True, result=invoke(tool, arguments, records))
            except ToolError as error:
                observation.update(ok=False, code=error.code, message=str(error))
            latest = observation
            transcript.append(observation)
            summary = observation_description(observation)
            trace.emit("工具观察", summary, state("observation", summary, failure_draw=trial),
                       metrics(), event_type="observation")
            if observation["ok"]:
                succeeded += 1
                if params["memory"] == "all":
                    memory.append(observation)
                elif params["memory"] == "latest":
                    memory[:] = [observation]
                trace.emit("更新记忆", f"{MEMORY_MODES[params['memory']]}，目前保留 {len(memory)} 条成功观察。",
                           state("memory_update", f"{len(memory)} 条成功观察"), metrics(), event_type="memory_update")
                break
            if observation["code"] != "transient_failure" or remaining_retries == 0:
                terminal = "tool_unavailable" if observation["code"] == "tool_unavailable" else "tool_error"
                break
            if attempts >= params["max_steps"]:
                terminal = "step_limit"
                break
            remaining_retries -= 1
            retries += 1
            trace.emit("计划重试", "工具发生可重试异常，沿用当前动作及参数再次调用。",
                       state("plan", f"重试 {TOOL_NAMES[tool]}", pending_tool=tool), metrics(), event_type="retry")
        if terminal != "completed":
            break

    labels = {"completed": "任务完成", "step_limit": "达到执行步数上限",
              "tool_unavailable": "所需工具不可用", "tool_error": "工具错误或重试耗尽"}
    final_metrics = {**metrics(), "终止原因": labels[terminal], "任务成功": terminal == "completed"}
    if task == "visit":
        final_metrics["参观记录字段齐全"] = bool(records) and all(
            records[-1][key] is not None for key in ("total_cost", "walking_steps")
        )
    trace.emit("终止", labels[terminal] + "。", state("termination", labels[terminal], terminal=terminal),
               final_metrics, event_type="termination")
    return {"status": terminal, "metrics": final_metrics, "records": records,
            "observations": transcript, "memory": memory}


EXHIBITS = [Exhibit(
    "agent-loop", "agent", "Agent 执行与决策", "Agent Execution Loop",
    "观察规则策略如何规划任务、调用工具、处理失败，并在写入记忆或触发上限后终止。",
    "进阶", ["Tool Calling", "ReAct", "Planning", "Memory", "有限状态机"], [
        Param("task", "实验任务", "select", "visit", "本地可控的任务环境。", options=TASKS),
        Param("strategy", "规划策略", "select", "reactive", "规则可依据文档观察更新费用和路线参数。", options=STRATEGIES),
        Param("memory", "记忆策略", "select", "all", "保留的成功观察可用于后续动作和汇总。", options=MEMORY_MODES),
        Param("tools", "已注册工具数量", "integer", 4, "按计算器、文档查询、路径规划、任务管理顺序注册。", 1, 4, 1),
        Param("max_steps", "最大执行步数", "integer", 12, "每次工具调用消耗一步，包含失败的调用。", 1, 24, 1),
        Param("max_retries", "每个动作最大重试数", "integer", 1, "只对注入的暂时异常重试。", 0, 4, 1),
        Param("failure_probability", "工具失败概率", "number", 0, "每次注册工具调用独立抽样，触发时工具不执行。", 0, 1, 0.01),
        Param("query", "文档查询关键词", "text", "参观", "匹配参观须知、亲子活动和设施说明中的文字。"),
        Param("left", "单价或计算左值", "number", 25, "费用任务使用左值；参观任务可由文档单价覆盖。", -10000, 10000, 0.1),
        Param("right", "人数或计算右值", "number", 3, "参观任务用此值乘单价。", -10000, 10000, 0.1),
        Param("operator", "费用任务运算符", "select", "×", "仅用于计算费用任务。", options={key: key for key in OPERATIONS}),
        Param("map", "路线地图", "select", "open", "阻断地图的墙隔开入口与实验室。", options={"open": "可通行", "blocked": "部分区域阻断"}),
        Param("origin", "路线起点", "select", "lobby", "路线任务直接使用此项；参观任务可依据文档调整。", options={key: item[0] for key, item in LOCATIONS.items()}),
        Param("destination", "路线终点", "select", "desk", "路线任务直接使用此项；参观任务可依据文档调整。", options={key: item[0] for key, item in LOCATIONS.items()}),
    ], run, {
        "根据观察完成参观计划": {"task": "visit", "query": "参观"},
        "工具短暂异常后重试": {"task": "visit", "failure_probability": 0.55, "max_retries": 2},
        "工具缺失": {"task": "visit", "tools": 2},
        "执行预算不足": {"task": "visit", "max_steps": 2},
        "算术工具异常": {"task": "budget", "operator": "÷", "right": 0},
        "路线不可达": {"task": "navigate", "map": "blocked", "destination": "lab"},
    }, "strategy", "flow",
)]
