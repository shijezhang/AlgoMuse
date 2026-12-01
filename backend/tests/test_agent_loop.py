from collections import Counter

import pytest

from app.algorithms.agent_loop import EXHIBITS, MAPS, ToolError, calculate, lookup, plan_route
from app.engine import execute


EXHIBIT = EXHIBITS[0]


@pytest.mark.parametrize("op,left,right,expected", [("+", 1, 4, 5), ("-", 1, 4, -3), ("×", -1, 4, -4), ("÷", 2, 4, .5)])
def test_calculator_uses_only_configured_operator(op, left, right, expected):
    assert calculate(left, op, right)["value"] == expected


def test_local_tools_use_known_documents_and_shortest_paths():
    assert lookup("亲子")["unit_cost"] == 12
    with pytest.raises(ToolError, match="没有匹配"):
        lookup("缺失")
    result = plan_route("lobby", "lab", "open")
    assert result["distance"] == 9
    assert result["path"][0] == (0, 0)
    assert result["path"][-1] == (4, 5)
    assert all(MAPS["open"][row][col] != "#" for row, col in result["path"])
    for (r1, c1), (r2, c2) in zip(result["path"], result["path"][1:]):
        assert abs(r2 - r1) + abs(c2 - c1) == 1
    assert plan_route("desk", "desk", "open")["distance"] == 0


def test_complete_visit_has_ordered_trace_and_actual_tool_results():
    run = execute(EXHIBIT, {}, 42)
    result = run["result"]
    assert result["status"] == "completed"
    assert [item["tool"] for item in result["observations"]] == ["documents", "calculator", "route", "tasks"]
    assert result["records"] == [{"id": 1, "title": "参观计划", "total_cost": 54, "walking_steps": 9}]
    assert result["metrics"]["参观记录字段齐全"]
    types = [event["event_type"] for event in run["events"]]
    assert types[:7] == ["task", "plan", "plan", "action", "tool_call", "observation", "memory_update"]
    assert types[-1] == "termination"
    assert all(Counter(types)[event] == 4 for event in ("action", "tool_call", "observation", "memory_update"))


def test_strategy_and_memory_change_actual_action_parameters():
    fixed = execute(EXHIBIT, {"strategy": "fixed"}, 42)["result"]
    assert fixed["records"][0]["total_cost"] == 75
    assert fixed["records"][0]["walking_steps"] == 5
    for mode, size in (("latest", 1), ("none", 0)):
        result = execute(EXHIBIT, {"memory": mode}, 42)["result"]
        assert result["observations"][1]["result"]["value"] == 54
        assert result["records"][0]["walking_steps"] == 5
        assert result["records"][0]["total_cost"] is None
        assert result["status"] == "completed"
        assert not result["metrics"]["参观记录字段齐全"]
        assert len(result["memory"]) == size


def test_seeded_retry_reuses_same_arguments_and_only_writes_once():
    params = EXHIBIT.presets["工具短暂异常后重试"]
    run = execute(EXHIBIT, params, 42)
    result = run["result"]
    assert result["status"] == "completed"
    assert result["metrics"]["重试次数"] == 2
    assert len(result["records"]) == 1
    assert execute(EXHIBIT, params, 42)["events"] == run["events"]
    for index, item in enumerate(result["observations"]):
        if item.get("code") == "transient_failure":
            assert result["observations"][index + 1]["arguments"] == item["arguments"]


@pytest.mark.parametrize("params,outcome,code,attempts", [
    ({"tools": 2}, "tool_unavailable", "tool_unavailable", 3),
    ({"max_steps": 2}, "step_limit", None, 2),
    ({"task": "budget", "operator": "÷", "right": 0}, "tool_error", "division_by_zero", 1),
    ({"task": "budget", "operator": "÷", "right": 1e-320}, "tool_error", "arithmetic_overflow", 1),
    ({"task": "navigate", "map": "blocked", "destination": "lab"}, "tool_error", "no_route", 1),
    ({"task": "lookup", "query": "未知内容"}, "tool_error", "document_not_found", 1),
    ({"failure_probability": 1, "max_retries": 2}, "tool_error", "transient_failure", 3),
    ({"failure_probability": 1, "max_retries": 2, "max_steps": 1}, "step_limit", "transient_failure", 1),
])
def test_terminal_cases_have_exact_counts_and_side_effects(params, outcome, code, attempts):
    run = execute(EXHIBIT, params, 42)
    result = run["result"]
    assert result["status"] == outcome
    assert result["observations"][-1].get("code") == code
    assert result["metrics"]["工具调用次数"] == attempts
    assert not result["records"]
    assert run["events"][-1]["event_type"] == "termination"
    assert run["events"][-1]["metrics"] == result["metrics"]
