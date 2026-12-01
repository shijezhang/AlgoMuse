import numpy as np
import pytest

from app.algorithms import decision_tree, kmeans, pca
from app.core import InputError
from app.engine import execute


def evaluate(module, params=None, seed=42):
    return execute(module.EXHIBITS[0], params or {}, seed)


@pytest.mark.parametrize("method", ["random", "plus-plus"])
def test_kmeans_centers_are_means_and_inertia_is_nearest_distance(method):
    text = "-6 -2\n-5 -2\n-4 1\n4 3\n5 2\n6 4"
    points = np.array([[-6, -2], [-5, -2], [-4, 1], [4, 3], [5, 2], [6, 4]])
    run = evaluate(kmeans, {"points": text, "k": 2, "method": method})
    result = run["result"]
    centers = np.array(result["centers"])
    labels = np.array(result["labels"])
    expected_centers = [[-5, -1], [5, 3]]
    assert centers[np.argsort(centers[:, 0])] == pytest.approx(np.array(expected_centers))
    distances = ((points[:, None] - centers[None]) ** 2).sum(axis=2)
    assert labels.tolist() == distances.argmin(axis=1).tolist()
    assert result["metrics"]["Inertia"] == pytest.approx(distances.min(axis=1).sum())
    assert np.all(np.diff(result["history"]) <= 1e-12)


def test_kmeans_plus_plus_conditions_sampling_on_nearest_squared_distance():
    run = evaluate(kmeans, {"points": "0 0\n0 0\n2 0\n5 0\n10 0", "k": 3})
    initial, second, third = run["events"][:3]
    points = np.array([0, 0, 2, 5, 10])
    assert initial["state"]["sampling_probability"] == pytest.approx(np.full(5, 0.2))
    for previous, next_event in [(initial, second), (second, third)]:
        center_values = np.array(previous["state"]["centers"])[:, 0]
        weights = ((points[:, None] - center_values) ** 2).min(axis=1)
        assert next_event["state"]["sampling_probability"] == pytest.approx(weights / weights.sum())


def test_kmeans_one_iteration_reassigns_to_final_centers():
    run = evaluate(kmeans, {"k": 2, "iterations": 1})
    centers = np.array(run["result"]["centers"])
    view = run["events"][-1]["state"]["views"][0]
    points = np.array([[p["x"], p["y"]] for p in view["points"][:-2]])
    expected = ((points[:, None] - centers[None]) ** 2).sum(axis=2).argmin(axis=1)
    assert run["result"]["labels"] == expected.tolist()


@pytest.mark.parametrize("criterion,parent", [("gini", .5), ("entropy", 1.)])
def test_tree_threshold_and_gains_match_independent_counts(criterion, parent):
    points = np.array([[1, 0], [2, 0], [7, 0], [8, 0]])
    labels = np.array([0, 0, 1, 1])
    candidates = decision_tree.candidate_splits(points, labels, 1, criterion)
    assert len(candidates) == 3
    best = min(candidates, key=lambda candidate: candidate.weighted)
    assert (best.axis, best.threshold, best.left, best.right) == (0, 4.5, (2, 0), (0, 2))
    assert best.weighted == pytest.approx(0)
    assert best.gain == pytest.approx(parent)
    other = candidates[0]
    mixed = 4 / 9 if criterion == "gini" else -(np.log2(1 / 3) / 3 + 2 * np.log2(2 / 3) / 3)
    assert other.weighted == pytest.approx(3 * mixed / 4)
    assert len(decision_tree.candidate_splits(points, labels, 2, criterion)) == 1


def test_tree_holds_out_validation_and_builds_xor():
    result = evaluate(decision_tree, {"points": decision_tree.XOR_POINTS, "max_depth": 4, "min_leaf": 1})["result"]
    train = set(result["training_indices"])
    validation = set(result["validation_indices"])
    assert train and validation and train.isdisjoint(validation)
    assert train | validation == set(range(36))
    assert result["metrics"]["训练准确率"] == 1
    assert result["metrics"]["验证准确率"] == 1
    assert result["nodes"]["根"]["counts"] == [13, 13]


def test_tree_depth_and_min_leaf_shape_overfitting_presets():
    shallow = evaluate(decision_tree, {"max_depth": 2, "min_leaf": 3})["result"]
    deep = evaluate(decision_tree, {"max_depth": 7, "min_leaf": 1})["result"]
    assert shallow["training_indices"] == deep["training_indices"]
    assert shallow["validation_indices"] == deep["validation_indices"]
    assert max(node["depth"] for node in shallow["nodes"].values()) <= 2
    assert min(sum(node["counts"]) for node in shallow["nodes"].values() if node["split"] is None) >= 3
    assert deep["metrics"]["训练准确率"] > shallow["metrics"]["训练准确率"]
    assert deep["metrics"]["验证准确率"] < shallow["metrics"]["验证准确率"]


def test_tree_duplicate_feature_values_cannot_be_separated():
    text = "1 1 0\n1 1 0\n1 1 0\n1 1 1\n1 1 1\n1 1 1"
    result = evaluate(decision_tree, {"points": text, "min_leaf": 1})["result"]
    assert result["metrics"]["节点数"] == 1
    assert result["predictions"] == [0] * 6


def test_pca_rank_one_directions_and_scores():
    run = evaluate(pca, {"points": "-2 -1\n0 3\n2 7"})
    result = run["result"]
    assert result["mean"] == pytest.approx([0, 3])
    assert np.array(result["covariance"]) == pytest.approx(np.array([[4, 8], [8, 16]]))
    assert result["eigenvalues"] == pytest.approx([20, 0])
    assert result["explained_variance_ratio"] == pytest.approx([1, 0])
    components = np.array(result["components"])
    assert components[:, 0] == pytest.approx(np.array([1, 2]) / np.sqrt(5))
    assert components.T @ components == pytest.approx(np.eye(2))
    assert np.array(result["scores"])[:, 0] == pytest.approx([-2*np.sqrt(5), 0, 2*np.sqrt(5)])


def test_pca_explained_variance_matches_independent_svd_and_truncation_error():
    run = evaluate(pca)
    points = np.array(run["events"][0]["state"]["points"])
    centered = points - points.mean(axis=0)
    _, singular, _ = np.linalg.svd(centered, full_matrices=False)
    expected = singular**2 / (len(points) - 1)
    result = run["result"]
    np.testing.assert_allclose(result["eigenvalues"], expected)
    assert result["metrics"]["平均平方重构误差"] == pytest.approx(singular[-1]**2 / len(points))
    full = evaluate(pca, {"components": 2})["result"]
    np.testing.assert_allclose(full["reconstruction"], points, atol=1e-14)


def test_pca_constant_cloud_has_undefined_explained_variance():
    result = evaluate(pca, {"points": "3 8\n3 8"})["result"]
    assert result["explained_variance_ratio"] == [None, None]
    assert result["metrics"]["累计解释方差比例"] is None
    assert result["metrics"]["平均平方重构误差"] == 0


@pytest.mark.parametrize("module,params", [
    (kmeans, {"points": "0 0\n0 0", "k": 2}),
    (decision_tree, {"points": "1 1 3\n" * 6}),
    (pca, {"points": "1 2 3\n2 3 4"}),
])
def test_invalid_ml_dataset_rejected(module, params):
    with pytest.raises(InputError):
        evaluate(module, params)


@pytest.mark.parametrize("module,params", [
    (kmeans, {}),
    (decision_tree, {}),
    (pca, {"jitter": 0.1}),
])
def test_ml_trace_is_deterministic(module, params):
    run_a = evaluate(module, params, seed=84)
    run_b = evaluate(module, params, seed=84)
    assert run_a["events"] == run_b["events"]
    assert run_a["result"] == run_b["result"]
