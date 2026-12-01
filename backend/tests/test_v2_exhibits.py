"""Independent numerical and behavioral checks on the V2 exhibits."""

import math

import numpy as np
import pytest

from app.algorithms.svm import LINEAR, XOR
from app.core import InputError
from app.engine import execute
from app.registry import REGISTRY


def run(exhibit, **params):
    return execute(REGISTRY[exhibit], params, 42)


@pytest.mark.parametrize(("kernel", "dataset"), [("linear", LINEAR), ("rbf", XOR)])
def test_svm_reconstructs_decision_from_support_vectors(kernel, dataset):
    fit = run("svm", kernel=kernel, points=dataset, gamma=.15)["result"]
    points = np.array([[float(value) for value in row.split()] for row in dataset.splitlines()])
    scores = []
    assert len(fit["support_indices"]) > 0
    np.testing.assert_array_equal(fit["support_vectors"], points[fit["support_indices"], :2])
    for x in points[:, :2]:
        score = 0
        for (a, b), coefficient in zip(fit["support_vectors"], fit["dual_coefficients"]):
            k = a*x[0]+b*x[1] if kernel == "linear" else math.exp(-.15*((a-x[0])**2+(b-x[1])**2))
            score += coefficient*k
        scores.append(score + fit["intercept"])
    np.testing.assert_allclose(scores, fit["decision_scores"], atol=1e-10)
    np.testing.assert_array_equal(fit["predictions"], points[:, 2])
    np.testing.assert_array_equal(np.array(scores) > 0, fit["predictions"])
    assert abs(sum(fit["dual_coefficients"])) < 1e-7


def test_svm_boundary_uses_model_and_displays_margin():
    result = run("svm")
    output = result["result"]
    weights, bias = np.array(output["weights"]), output["intercept"]
    lines = result["events"][-1]["state"]["views"][0]["lines"]
    for level, group in [(0, 2), (-1, 0), (1, 1)]:
        endpoints = [point for line in lines if line["group"] == group for point in line["points"]]
        assert endpoints
        np.testing.assert_allclose(np.array(endpoints) @ weights + bias, level, atol=1e-10)
    assert output["metrics"]["线性分隔带宽度"] == pytest.approx(2 / np.linalg.norm(weights))


def test_normalization_matches_scalar_reference_and_frozen_batches():
    rows = [[1, 10], [3, 14], [5, 18], [7, 22]]
    config = dict(shape="2 2 2", tensor="1 10 3 14 5 18 7 22", epsilon=.01, scale="2 3", bias="1 -1")
    train = run("normalization", **config)["result"]
    inference = run("normalization", **config, mode="inference", running_mean="2 4", running_variance="4 9")["result"]

    def normalized(value, group, scale, bias, rms=False):
        mean = sum(group) / len(group) if not rms else 0
        variance = sum((x-mean)**2 for x in group)/len(group)
        return scale*(value-mean)/math.sqrt(variance+.01)+bias

    ref_batch = [[normalized(v, [r[j] for r in rows], 2+j, [1,-1][j]) for j,v in enumerate(row)] for row in rows]
    ref_layer = [[normalized(v, row, 2+j, [1,-1][j]) for j,v in enumerate(row)] for row in rows]
    ref_rms = [[normalized(v, row, 2+j, 0, rms=True) for j,v in enumerate(row)] for row in rows]
    for method, ref in zip(("batch", "layer", "rms"), (ref_batch, ref_layer, ref_rms)):
        np.testing.assert_allclose(np.reshape(train["outputs"][method], (4, 2)), ref)
    np.testing.assert_allclose(np.reshape(inference["outputs"]["batch"], (4, 2)), [
        [2*(a-2)/math.sqrt(4.01)+1, 3*(b-4)/math.sqrt(9.01)-1] for a,b in rows
    ])
    assert inference["outputs"]["layer"] == train["outputs"]["layer"]
    assert inference["outputs"]["rms"] == train["outputs"]["rms"]
    assert train["statistics"]["batch"]["axes"] == [0, 1]
    assert train["statistics"]["layer"]["axes"] == [2]


def test_rope_frames_preserve_norm_and_relative_dot():
    result = run("rope", query="1 2 3 4", key="4 3 2 1", dimension=4, base=100, query_position=7, key_position=3)
    fit = result["result"]
    expected = sum((complex(a,b).conjugate() * complex(c,d) * np.exp(1j * -4 * frequency)).real
                   for (a,b), (c,d), frequency in zip([(1,2),(3,4)], [(4,3),(2,1)], [1,.1]))
    assert np.dot(fit["rotated_q"], fit["rotated_k"]) == pytest.approx(expected)
    assert fit["relative_dot"] == pytest.approx(expected)
    assert fit["shifted_dot"] == pytest.approx(expected)
    for event in result["events"][:-1]:
        frame = event["state"]
        np.testing.assert_allclose(np.linalg.norm(np.reshape(frame["q"], (2,2)), axis=1), [math.sqrt(5),5])
        np.testing.assert_allclose(np.linalg.norm(np.reshape(frame["k"], (2,2)), axis=1), [5,math.sqrt(5)])


@pytest.mark.parametrize(("method", "candidates", "probabilities"), [
    ("greedy", [0], [1,0,0,0]),
    ("temperature", [0,1,2,3], [.4,.3,.2,.1]),
    ("top_k", [0,1], [4/7,3/7,0,0]),
    ("top_p", [0,1,2], [4/9,3/9,2/9,0]),
])
def test_sampling_candidates_normalization_and_inverse_cdf(method, candidates, probabilities):
    result = run("llm-sampling", method=method, logits=" ".join(str(math.log(p)) for p in [.4,.3,.2,.1]),
                 top_k=2, top_p=.75, samples=5000)
    fit = result["result"]
    assert fit["candidates"] == candidates
    np.testing.assert_allclose(fit["probabilities"], probabilities, atol=1e-14)
    np.testing.assert_allclose(fit["frequencies"], probabilities, atol=.025)
    assert set(fit["samples"]) == set(candidates)
    sample = result["events"][2]["state"]
    if method != "greedy":
        assert sample["interval"][0] <= sample["first_uniform"] < sample["interval"][1]
        assert sample["first_uniform"] == np.random.default_rng(42).random()


def test_q_learning_terminal_bellman_and_learned_greedy_route():
    result = run("q-learning", map="SG\n##", episodes=220, alpha=.5, gamma=.95, epsilon=.3)
    fit = result["result"]
    for event in fit["first_updates"]:
        target = event["reward"] + (0 if event["terminal"] else .95*event["next_best"])
        assert event["target"] == pytest.approx(target)
        assert event["updated"] == pytest.approx((event["old"] + target)/2)
    assert fit["q_table"][0][0][0] == pytest.approx(5.)
    assert fit["evaluation_route"] == [[0,0],[0,1]]
    assert fit["metrics"]["贪心评估到达终点"]
    assert not run("q-learning", map="S#\n#G", episodes=6)["result"]["metrics"]["贪心评估到达终点"]


def test_memory_expiration_conflicts_capacity_and_budget():
    events = "\n".join([
        "事实|temp|3|2|expired", "事实|hours|5|0|nine", "事实|hours|5|0|ten",
        "事实|hours|5|0|TEN", "任务|old|1|0|tea", "任务|latest|4|0|coffee",
    ])
    config = dict(events=events, query="hours", short_capacity=0, capacity=2, budget=5, top_k=2)
    relevance = run("agent-memory", **config, strategy="relevant")["result"]
    recent = run("agent-memory", **config, strategy="recent")["result"]
    assert [entry["key"] for entry in relevance["long"]] == ["hours", "latest"]
    assert relevance["long"][0]["text"] == "TEN"
    assert relevance["metrics"]["上下文词项"] == 4
    assert "TEN" in relevance["context"] and "coffee" in recent["context"]
    assert {event["operation"] for event in relevance["audit"]} >= {"长期过期","冲突更新","重复合并","长期淘汰"}


@pytest.mark.parametrize("exhibit", ["llm-sampling", "q-learning", "agent-memory"])
def test_same_seed_replays_identical_result_and_trace(exhibit):
    a, b = run(exhibit), run(exhibit)
    assert a["result"] == b["result"]
    assert a["events"] == b["events"]


@pytest.mark.parametrize(("exhibit", "params"), [
    ("svm", {"points":"1 2 0\n3 4 0"}),
    ("normalization", {"shape":"2 2 3", "tensor":"1"}),
    ("normalization", {"mode":"inference", "running_variance":"-1"}),
    ("rope", {"dimension":3}),
    ("llm-sampling", {"tokens":"duplicate duplicate"}),
    ("q-learning", {"map":"SS\n.G"}),
    ("agent-memory", {"events":"事实|a|2|33|example"}),
])
def test_exhibit_validation(exhibit, params):
    with pytest.raises(InputError):
        run(exhibit, **params)


def test_mlp_compact_decision_regions_match_final_model():
    from app.algorithms.mlp import forward

    result = run("mlp", steps=4)
    output = result["result"]
    grid = result["events"][-1]["state"]["views"][0]["regionGrid"]
    x, y = grid["origin"]
    dx, dy = grid["step"]
    actual = np.array(grid["groups"])
    points = np.array([[x+(c+.5)*dx, y+(r+.5)*dy] for r,c in np.ndindex(actual.shape)])
    expected = forward(points, [np.array(w) for w in output["weights"]],
                       [np.array(b) for b in output["biases"]], result["params"]["activation"])[1][-1] >= .5
    np.testing.assert_array_equal(actual, expected.reshape(actual.shape))


def test_existing_exhibits_surface_actual_mask_reward_and_ratio():
    attention = run("self-attention", causal=True)
    frame = next(event for event in attention["events"] if event["event_type"]=="attention_weights")
    matrix = frame["state"]["views"][0]
    np.testing.assert_array_equal(matrix["masked"], np.triu(np.ones((5,5), dtype=bool), k=1))
    assert all(values[col]==0 for row,values in enumerate(matrix["values"]) for col in range(row+1,5))
    dpo = run("dpo", steps=3)
    sample = dpo["events"][-1]["state"]
    for pair in sample["pairs"]:
        if pair["prompt"] == 0:
            rewards = sample["implicit_reward"]
            assert rewards[pair["chosen"]] - rewards[pair["rejected"]] == pytest.approx(pair["beta_margin"])
    ppo = run("ppo", rounds=2, epochs=2)
    first = next(event for event in ppo["events"] if event["event_type"]=="policy_update")
    state = first["state"]
    row = state["views"][0]["rows"][0]
    assert state["first_ratios_before"][0] == pytest.approx(row[2] / row[1])
    assert state["first_ratios_after"][0] == pytest.approx(row[8])
    after = np.array(state["first_ratios_after"])
    low, high = state["clip_band"]
    assert first["metrics"]["首条轨迹更新后区间外占比"] == ((after < low)|(after > high)).mean()

    cached = run("kv-cache")
    last = cached["events"][-1]["state"]["views"][1]["series"][0]["points"]
    assert [point[1] for point in last] == [step["K/V 张量字节"] for step in cached["result"]["operations"]]
