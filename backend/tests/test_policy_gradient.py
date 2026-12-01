import numpy as np
import pytest

from app.algorithms import grpo, ppo
from app.algorithms._policy import clipped_surrogate
from app.core import Trace


def finite_difference(x, objective, epsilon=1e-6):
    gradient = np.zeros_like(x, dtype=float)
    for index in np.ndindex(x.shape):
        offset = np.zeros_like(x, dtype=float)
        offset[index] = epsilon
        gradient[index] = (objective(x + offset) - objective(x - offset)) / (2 * epsilon)
    return gradient


def probabilities(logits):
    weights = np.exp(logits)
    return weights / weights.sum(axis=-1, keepdims=True)


def run(module, seed=42, **params):
    exhibit = module.EXHIBITS[0]
    trace = Trace(seed)
    result = exhibit.run(exhibit.config(params), trace)
    return result, trace


def test_ppo_gae_resets_between_complete_trajectories():
    rewards = np.array([0.2, 0.5, 1, -1])
    value = np.array([0.1, 0.2, 0.3, 0.4])
    following = np.array([0.2, 0.3, 15, -42])
    terminal = np.array([False, False, True, True])
    gamma, decay = 0.9, 0.75
    delta, advantages = ppo.gae(rewards, value, following, terminal, gamma, decay)
    assert delta == pytest.approx([0.28, 0.57, 0.7, -1.4])
    q = gamma * decay
    assert advantages == pytest.approx([0.28 + q * 0.57 + q**2 * 0.7, 0.57 + q * 0.7, 0.7, -1.4])
    no_future, immediate = ppo.gae(rewards, value, following, terminal, 0, decay)
    assert no_future == pytest.approx(rewards - value)
    assert immediate == pytest.approx(rewards - value)


def test_clipped_surrogate_keeps_the_unclipped_derivative_at_thresholds():
    epsilon = 0.2
    ratios = np.array([1 + epsilon, 1 - epsilon, 1.21, 0.79, 1.21])
    advantages = np.array([1, -1, 1, -1, 0])
    _, _, terms, flat = clipped_surrogate(ratios, advantages, epsilon)
    assert terms == pytest.approx([1.2, -0.8, 1.2, -0.8, 0])
    assert flat.tolist() == [False, False, True, True, False]


def test_ppo_objective_and_gradient_match_independent_calculation():
    logits = np.log(np.array([[0.8, 0.2], [0.15, 0.85]]))
    states = np.array([0, 1, 0, 1])
    actions = np.array([0, 0, 0, 0])
    old = np.array([0.5, 0.5, 0.5, 0.5])
    adv = np.array([1, -2, -0.5, 1])
    epsilon = 0.2

    def reference(current):
        p = probabilities(current)
        return sum(
            min(p[s, a] / old_p * advantage, sorted((1 - epsilon, p[s, a] / old_p, 1 + epsilon))[1] * advantage)
            for s, a, old_p, advantage in zip(states, actions, old, adv)
        ) / len(states)

    obj, actor_grad, ratios, raw, bounded, terms, flat = ppo.ppo_gradient(logits, states, actions, old, adv, epsilon)
    assert ratios == pytest.approx([1.6, 0.3, 1.6, 0.3])
    assert list(flat) == [True, True, False, False]
    assert raw == pytest.approx([1.6, -0.6, -0.8, 0.3])
    assert bounded == pytest.approx([1.2, -1.6, -0.6, 0.8])
    assert terms == pytest.approx([1.2, -1.6, -0.8, 0.3])
    assert obj == pytest.approx(reference(logits))
    assert actor_grad == pytest.approx(finite_difference(logits, reference), abs=1e-8)
    assert reference(logits + 0.1 * actor_grad) > obj
    assert probabilities(logits + 0.1 * actor_grad)[0, 0] < probabilities(logits)[0, 0]
    assert probabilities(logits + 0.1 * actor_grad)[1, 0] > probabilities(logits)[1, 0]


def test_ppo_critic_and_exact_return():
    critic = np.array([0.25, -0.3, 1.0])
    states = np.array([0, 1, 0])
    target = np.array([0.6, -0.5, 0.4])

    def reference(current):
        return sum((current[s] - y)**2 for s, y in zip(states, target)) / (2 * len(target))

    loss, gradient = ppo.value_gradient(critic, states, target)
    assert loss == pytest.approx(reference(critic))
    assert gradient == pytest.approx(finite_difference(critic, reference), abs=1e-8)
    assert reference(critic - 0.1 * gradient) < loss
    # 两步、无滑步时，向右两次得到目标奖励。
    logits = np.tile(np.array([-30., 30.]), (10, 1))
    assert ppo.expected_return(logits, 0, 1) == pytest.approx(0.96)
    assert ppo.expected_return(logits, 0, 0.4) == pytest.approx(0.36)
    assert ppo.expected_return(logits, 0.2, 1) == pytest.approx(0.64 * 0.96 + 0.04 * -1.04 + 0.32 * -0.08)


def test_ppo_batch_and_updates_use_frozen_values_and_policy():
    result, trace = run(ppo, rounds=2, episodes=24, epochs=4, clip=0.06, actor_rate=2.4)
    updates = [e for e in trace.events if e["phase"] == "Actor-Critic 更新"]
    assert len(updates) == 8
    first_rows = updates[0]["state"]["views"][0]["rows"]
    assert [row[3] for row in first_rows] == pytest.approx([1.0] * len(first_rows))
    assert any(event["metrics"]["目标裁剪比例"] > 0 for event in updates)
    for event in updates[1:4]:
        assert [row[1] for row in event["state"]["views"][0]["rows"]] == [row[1] for row in first_rows]
        assert [row[4] for row in event["state"]["views"][0]["rows"]] == [row[4] for row in first_rows]
    assert result["policy"][ppo.START, 1] > result["initial_policy"][ppo.START, 1]
    assert np.any(result["value"] != 0)
    result_no_future, trace_no_future = run(ppo, rounds=2, episodes=24, epochs=4, gamma=0)
    assert result_no_future["expected_return_history"] == pytest.approx([-0.04] * 9)
    gae = trace_no_future.events[2]["state"]["views"][0]["rows"]
    assert [row[5] for row in gae] == pytest.approx([row[1] - row[2] for row in gae])


def test_grpo_population_std_and_zero_variance():
    mean, sigma, adv = grpo.group_advantages(np.array([0., 0.5, 1., 0.5]))
    assert mean == pytest.approx(0.5)
    assert sigma == pytest.approx(np.sqrt(0.125))
    assert adv.mean() == pytest.approx(0, abs=1e-14)
    assert np.mean(adv**2) == pytest.approx(1)
    mean, sigma, adv = grpo.group_advantages(np.full(4, 0.4))
    assert mean == pytest.approx(0.4)
    assert sigma == 0
    assert np.all(adv == 0)


def test_grpo_exact_kl_and_gradient_for_nonuniform_reference():
    logits = np.array([-0.7, 0.3, 0.9, -0.2])
    reference = np.array([0.1, 0.3, 0.4, 0.2])

    def expected(current):
        p = probabilities(current)
        return sum(prob * np.log(prob / ref) for prob, ref in zip(p, reference))

    kl, grad, p, logp = grpo.exact_kl(logits, reference)
    assert kl == pytest.approx(expected(logits))
    assert grad == pytest.approx(finite_difference(logits, expected), abs=1e-8)
    assert p == pytest.approx(np.exp(logp))
    assert grad.sum() == pytest.approx(0, abs=1e-14)


def test_grpo_full_objective_and_gradient_against_independent_formula():
    logits = np.log(np.array([0.55, 0.09, 0.23, 0.13]))
    actions = np.array([0, 1, 2, 3, 2])
    old_prob = np.array([0.2, 0.18, 0.42, 0.2, 0.42])
    advantages = np.array([1.4, -0.5, 0.6, -0.7, -0.2])
    ref = np.array([0.3, 0.1, 0.3, 0.3])
    beta, epsilon = 0.16, 0.2

    def reference(current):
        p = probabilities(current)
        terms = [
            min(adv * p[a] / prev, adv * max(1 - epsilon, min(1 + epsilon, p[a] / prev)))
            for a, adv, prev in zip(actions, advantages, old_prob)
        ]
        kl = sum(prob * np.log(prob / reference_prob) for prob, reference_prob in zip(p, ref))
        return sum(terms) / len(actions) - beta * kl

    objective, gradient, _, _, _, terms, flat, kl = grpo.grpo_gradient(
        logits, ref, actions, np.log(old_prob), advantages, epsilon, beta,
    )
    assert objective == pytest.approx(reference(logits))
    assert objective == pytest.approx(np.mean(terms) - beta * kl)
    assert list(flat) == [True, True, False, True, True]
    assert gradient == pytest.approx(finite_difference(logits, reference), abs=1e-8)
    assert reference(logits + 0.1 * gradient) > objective


def test_grpo_direction_regularization_and_group_parameters():
    graded, trace = run(grpo, rounds=14, group_size=12, beta=0)
    regularized, _ = run(grpo, rounds=14, group_size=12, beta=1)
    assert graded["policy"][-1] > graded["reference"][-1]
    assert graded["metrics"]["当前期望奖励"] > graded["metrics"]["初始期望奖励"]
    assert regularized["metrics"]["精确 KL"] < graded["metrics"]["精确 KL"]
    assert graded["reference"] == pytest.approx([0.25] * 4)
    for event in trace.events:
        if event["phase"] == "组采样与相对优势":
            assert len(event["state"]["sampled_actions"]) == 12
        if "reference" in event["state"]:
            assert event["state"]["reference"] == pytest.approx([0.25] * 4)


def test_grpo_equal_rewards_keep_initial_reference():
    result, trace = run(grpo, rounds=5, reward="equal", group_size=3, beta=0.3)
    assert result["policy"] == pytest.approx(result["reference"])
    assert result["metrics"]["零方差组累计"] == 5
    assert result["metrics"]["精确 KL"] == pytest.approx(0, abs=1e-12)
    assert result["expected_reward_history"] == pytest.approx([0.5] * 16)
    assert all(
        np.allclose(event["state"]["gradient"], 0)
        for event in trace.events if "gradient" in event["state"]
    )


@pytest.mark.parametrize("module", [ppo, grpo])
def test_policy_exhibit_default_and_every_preset(module):
    exhibit = module.EXHIBITS[0]
    for params in ({}, *exhibit.presets.values()):
        result, trace = run(module, **params)
        assert trace.events[-1]["event_type"] == "complete"
        assert len(trace.events) >= 4
        assert trace.bytes < 8_000_000
        assert np.all(np.isfinite(result["policy"]))
        assert np.allclose(result["policy"].sum(axis=-1), 1)


def test_worst_supported_trace_budgets():
    _, ppo_trace = run(ppo, rounds=30, episodes=64, horizon=8, epochs=8, actor_rate=6, critic_rate=3, clip=0.02, gamma=1, gae_lambda=1, slip=0.45)
    _, grpo_trace = run(grpo, rounds=45, group_size=24, epochs=6, rate=2, clip=0.02, beta=1)
    for trace in (ppo_trace, grpo_trace):
        assert trace.events[-1]["event_type"] == "complete"
        assert len(trace.events) < 2000
        assert trace.bytes < 8_000_000
