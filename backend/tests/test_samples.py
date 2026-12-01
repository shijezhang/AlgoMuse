from collections import Counter

import numpy as np
import pytest

from app.algorithms import attention, gradient, sorting
from app.core import InputError, Trace


def run(module, seed=42, **params):
    exhibit = module.EXHIBITS[0]
    trace = Trace(seed)
    return exhibit.run(exhibit.config(params), trace), trace.events


@pytest.mark.parametrize("method", sorting.METHODS)
@pytest.mark.parametrize("values", [[7, 2, 7, -4, 0, 3, 2], [2, 2], [1, 2, 3], list(range(32, 0, -1))])
def test_sorting_order_and_multiset(method, values):
    result, events = run(sorting, method=method, values=" ".join(map(str, values)))
    assert result["values"] == sorted(values)
    assert Counter(result["values"]) == Counter(values)
    assert events[0]["state"]["values"] == values
    assert events[-1]["state"]["values"] == sorted(values)
    assert sum(event["phase"] == "比较" for event in events) == result["metrics"]["比较次数"]
    assert sum(event["phase"] == "交换" for event in events) == result["metrics"]["交换次数"]
    assert result["metrics"]["主数组写入"] == (
        2 * result["metrics"]["交换次数"] + sum(event["phase"] == "写入" for event in events)
    )


def test_sorting_same_random_input_and_inversion_cost():
    results = [run(sorting, shape="random", method=method)[0] for method in sorting.METHODS]
    assert all(result["initial"] == results[0]["initial"] for result in results)
    result, _ = run(sorting, method="bubble", values="4, 3, 2, 1")
    assert result["metrics"]["比较次数"] == result["metrics"]["交换次数"] == 6


@pytest.mark.parametrize("objective", gradient.OBJECTIVES)
def test_gradient_agrees_with_finite_differences(objective):
    point = np.array([0.37, -0.82]) if objective in {"bowl", "valley"} else np.array([0.37])
    epsilon = 1e-6
    _, analytic = gradient.objective(objective, point)
    numerical = [
        (gradient.objective(objective, point + eps)[0] - gradient.objective(objective, point - eps)[0]) / (2 * epsilon)
        for eps in epsilon * np.eye(len(point))
    ]
    assert analytic == pytest.approx(numerical, rel=1e-7)


def test_optimizer_recurrences_and_excessive_step_size():
    gd, _ = run(gradient, method="gd", objective="parabola", x=2, rate=0.1, iterations=5)
    assert np.array(gd["trajectory"]).ravel() == pytest.approx([2 * 0.9**i for i in range(6)])
    momentum, _ = run(gradient, method="momentum", objective="parabola", x=2, momentum=0.75, rate=0.1, iterations=2)
    assert np.array(momentum["trajectory"]).ravel() == pytest.approx([2, 1.8, 1.47])
    adam, _ = run(gradient, method="adam", objective="parabola", x=2, rate=0.1, iterations=1)
    assert adam["position"] == pytest.approx([2 - 0.1 * 2 / (2 + 1e-8)])
    unstable, _ = run(gradient, method="gd", objective="valley", x=1, y=1, rate=0.28, iterations=40)
    assert unstable["status"] == "发散阈值"
    converged, events = run(gradient, method="gd", objective="bowl", x=0, y=0, iterations=30)
    assert converged["status"] == "梯度接近零"
    assert len(events) == 1


@pytest.mark.parametrize("causal", [True, False])
def test_attention_reconstructs_from_independent_formula(causal):
    result, events = run(attention, dimension=4, heads=2, causal=causal, vectors="1 2 3 4\n4 3 2 1\n1 0 1 0")
    outputs = []
    for i, actual_weights in enumerate(result["weights"]):
        a, b = 2 * i, 2 * i + 2
        q, k, v = (result[name][:, a:b] for name in ("Q", "K", "V"))
        weights = np.zeros((3, 3))
        for row in range(3):
            keys = range(row + 1 if causal else 3)
            factors = np.array([np.exp(sum(q[row, l] * k[col, l] for l in range(2)) / np.sqrt(2)) for col in keys])
            weights[row, :len(keys)] = factors / sum(factors)
        assert actual_weights == pytest.approx(weights)
        assert actual_weights.sum(axis=1) == pytest.approx([1, 1, 1])
        if causal:
            assert not np.any(np.triu(actual_weights, k=1))
        outputs.append(weights @ v)
    assert result["output"] == pytest.approx(np.column_stack(outputs) @ result["W_O"])
    assert len(events) == 11
    assert all(event["code_reference"]["line"] > 0 for event in events)


def test_attention_invalid_head_count_or_embedding():
    with pytest.raises(InputError, match="整除"):
        run(attention, dimension=5, heads=2)
    with pytest.raises(InputError, match="每行恰好"):
        run(attention, dimension=4, vectors="1 2\n3 4")


@pytest.mark.parametrize("module", [sorting, gradient, attention])
def test_sample_presets_contain_runnable_values(module):
    exhibit = module.EXHIBITS[0]
    for params in exhibit.presets.values():
        result, events = run(module, **params)
        assert result["metrics"]
        assert events[-1]["event_type"] == "complete"
        assert events[-1]["state"]["views"]
