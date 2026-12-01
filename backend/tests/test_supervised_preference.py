import numpy as np

from app.algorithms.dpo import dpo_objective
from app.algorithms.sft import make_batch, masked_loss, prepare
from app.engine import execute
from app.registry import REGISTRY


def numerical_gradient(array, objective):
    result = np.zeros_like(array)
    for index in np.ndindex(array.shape):
        plus, minus = array.copy(), array.copy()
        plus[index] += 1e-6
        minus[index] -= 1e-6
        result[index] = (objective(plus) - objective(minus)) / 2e-6
    return result


def test_sft_mask_excludes_prompt_labels_and_gradient_matches_finite_difference():
    data, _ = prepare("parity")
    x, y, mask = make_batch(data[:2], True)
    weights = np.random.default_rng(8).normal(0, .1, (x.shape[1], 20))
    assert mask.tolist() == [False, False, False, False, True, True] * 2
    loss, gradient, *_ = masked_loss(weights, x, y, mask)
    other_labels = np.where(mask, y, (y+1) % 20)
    changed_loss, changed_gradient, *_ = masked_loss(weights, x, other_labels, mask)
    assert loss == changed_loss
    np.testing.assert_array_equal(gradient, changed_gradient)
    np.testing.assert_allclose(gradient, numerical_gradient(weights, lambda w: masked_loss(w,x,y,mask)[0]), atol=4e-9)


def test_sft_validation_held_out_and_probability_improves():
    train, validation = prepare("mixed")
    assert {t[3] for t in train}.isdisjoint({t[3] for t in validation})
    final = execute(REGISTRY["sft"], {}, 42)["result"]
    assert np.mean(final["train_after"]) > np.mean(final["train_before"])
    assert np.mean(final["validation_after"]) > np.mean(final["validation_before"])
    assert final["validation_loss"][-1][1] < final["validation_loss"][0][1]


def test_dpo_objective_reference_and_finite_difference():
    policy = np.array([[.1, -.4, .6], [.6, .1, -.3]])
    reference = np.array([[.2, .5, .2], [.0, .7, -.3]])
    pairs = [(0, 2, 1), (1, 0, 2), (1, 1, 0)]
    beta = .7
    loss, grad, _ = dpo_objective(policy, reference, pairs, beta)
    expected = np.mean([np.log(1 + np.exp(-beta * (policy[p,c]-policy[p,r]-reference[p,c]+reference[p,r])))
                        for p,c,r in pairs])
    np.testing.assert_allclose(loss, expected, rtol=1e-14)
    np.testing.assert_allclose(grad, numerical_gradient(policy, lambda p:dpo_objective(p,reference,pairs,beta)[0]), atol=4e-9)
    _, single, _ = dpo_objective(policy, reference, [(0, 2, 1)], beta)
    assert single[0,2] < 0 < single[0,1]
    assert single[0,0] == 0


def test_dpo_uses_unchanged_reference_and_reduces_consistent_loss():
    final = execute(REGISTRY["dpo"], {}, 42)["result"]
    np.testing.assert_allclose(final["loss"][0][1], np.log(2))
    np.testing.assert_allclose(final["reference"], final["initial_policy"], atol=0, rtol=0)
    assert final["loss"][-1][1] < final["loss"][0][1]
    for pair in final["pairs"]:
        assert pair["preference_margin"] > 0
