import numpy as np
import pytest

from app.algorithms import cnn, mlp, rnn
from app.core import InputError
from app.engine import execute


def central_difference(array, index, loss):
    previous = array[index]
    epsilon = 1e-5
    array[index] = previous + epsilon
    upper = loss()
    array[index] = previous - epsilon
    lower = loss()
    array[index] = previous
    return (upper - lower) / (2 * epsilon)


@pytest.mark.parametrize("activation", ["tanh", "sigmoid", "relu"])
def test_mlp_parameter_gradients(activation):
    rng = np.random.default_rng(51)
    x = np.array([[-1.1, 0.2], [1.2, 2.1], [0.5, -1.4]])
    y = np.array([[0.], [1.], [1.]])
    weights = [rng.normal(size=shape) for shape in [(2, 3), (3, 2), (2, 1)]]
    biases = [rng.normal(size=size) for size in (3, 2, 1)]
    zs, layers = mlp.forward(x, weights, biases, activation)
    dw, db, _ = mlp.backward(y, weights, zs, layers, activation)

    def loss():
        probabilities = mlp.forward(x, weights, biases, activation)[1][-1]
        return -np.mean(y * np.log(probabilities) + (1 - y) * np.log1p(-probabilities))

    assert mlp.cross_entropy(zs[-1], y) == pytest.approx(loss())
    for parameter, gradient in zip([*weights, *biases], [*dw, *db]):
        for index in np.ndindex(parameter.shape):
            assert gradient[index] == pytest.approx(central_difference(parameter, index, loss), abs=1e-8)


def test_mlp_learns_xor_and_replays_real_weight_updates():
    exhibit = mlp.EXHIBITS[0]
    run = execute(exhibit, {}, 42)
    assert run["result"]["metrics"]["验证准确率"] > 0.90
    assert run["result"]["metrics"]["Loss"] < .2 * run["result"]["metrics"]["初始 Loss"]
    frames = {event["phase"]: event for event in run["events"][:4]}
    update = frames["权重更新"]["state"]
    rates = update["step_size"]
    gradients = frames["反向传播"]["state"]
    for parameter, gradient in (("weights", "weight_gradient"), ("biases", "bias_gradient")):
        before, after = update[parameter + "_before"], update[parameter + "_after"]
        for old, new, grad in zip(before, after, gradients[gradient]):
            np.testing.assert_allclose(np.array(new), np.array(old) - rates * np.array(grad))
    assert run["events"] == execute(exhibit, {}, 42)["events"]


def test_mlp_rejects_unlabeled_or_single_class_data():
    for points in ("0 1\n1 0", "0 1 0\n1 0 0", "0 1 2\n1 0 0"):
        with pytest.raises(InputError):
            execute(mlp.EXHIBITS[0], {"dataset": "custom", "points": points}, 42)


def test_cnn_asymmetric_kernel_and_local_products():
    params = {"input": "1 2 3\n4 5 6\n7 8 9", "kernel": "custom",
              "custom_kernel": "1 2\n-1 0", "padding": 0, "pool": "none"}
    exhibit = cnn.EXHIBITS[0]
    correlation = execute(exhibit, params, 42)
    convolution = execute(exhibit, {**params, "operation": "convolution"}, 42)
    assert correlation["result"]["feature_map"] == [[1, 3], [7, 9]]
    assert convolution["result"]["feature_map"] == [[11, 13], [17, 19]]
    assert correlation["events"][1]["state"]["products"] == [[1, 4], [-4, 0]]
    assert correlation["result"]["metrics"]["乘加项数"] == 16


def test_cnn_padding_and_stride_against_explicit_expected_outputs():
    params = {"input": "1 2 3\n4 5 6", "kernel": "custom", "custom_kernel": "1 1\n1 1",
              "padding": 1, "stride": 2, "pool": "none"}
    assert execute(cnn.EXHIBITS[0], params, 4)["result"]["feature_map"] == [[1, 5], [4, 11]]


@pytest.mark.parametrize(("pool", "expected"), [
    ("max", [[-1, -2], [-4, -5]]),
    ("average", [[-3, -4], [-6, -7]]),
])
def test_cnn_pooling_over_negative_feature_map(pool, expected):
    params = {"input": "-1 -2 -3\n-4 -5 -6\n-7 -8 -9", "kernel": "custom", "custom_kernel": "1",
              "padding": 0, "pool_stride": 1, "pool": pool}
    result = execute(cnn.EXHIBITS[0], params, 42)["result"]
    assert result["pooled"] == expected
    assert result["metrics"]["池化窗口"] == 4


def test_cnn_large_precise_input_retains_all_window_results():
    rng = np.random.default_rng(50)
    data = rng.uniform(-20, 20, (16, 16))
    raw = "\n".join(" ".join(map(str, row)) for row in data)
    params = {"input": raw, "kernel": "custom", "custom_kernel": "1", "padding": 3, "pool_stride": 1}
    run = execute(cnn.EXHIBITS[0], params, 42)
    np.testing.assert_array_equal(run["result"]["feature_map"], np.pad(data, 3))
    assert run["result"]["metrics"]["卷积窗口"] == 22**2
    assert run["result"]["metrics"]["池化窗口"] == 21**2
    assert len(run["events"]) < 220


def test_cnn_rejects_invalid_pooling_geometry():
    with pytest.raises(InputError):
        execute(cnn.EXHIBITS[0], {"stride": 4, "pool_size": 4}, 42)


@pytest.mark.parametrize("activation", ["tanh", "linear", "relu"])
def test_rnn_bptt_through_shared_weights_and_inputs(activation):
    sequence = np.array([.6, .8, 1.2])
    recurrent = np.array([[.6, -.4], [.1, .2]])
    incoming = np.array([.4, -.3])
    outgoing = np.array([.2, -.7])
    bias = np.array([.4, .6])
    target = .8
    args = (sequence, recurrent, incoming, outgoing, bias, activation)
    states, zs, outputs = rnn.forward(*args)
    grads = rnn.bptt(sequence, recurrent, incoming, outgoing, zs, states, outputs[-1], target, activation)

    def loss():
        return (rnn.forward(*args)[2][-1] - target) ** 2 / 2

    for param, key in zip(args, ("inputs", "recurrent", "incoming", "outgoing", "bias")):
        for index in np.ndindex(param.shape):
            assert grads[key][index] == pytest.approx(central_difference(param, index, loss), abs=1e-8)


@pytest.mark.parametrize("scale", [.55, 1.4])
def test_rnn_linear_scaling_matches_closed_form(scale):
    result = execute(rnn.EXHIBITS[0], {"activation": "linear", "recurrent_scale": scale, "length": 20}, 42)
    assert result["result"]["metrics"]["初始/末尾梯度范数"] == pytest.approx(scale**20)
    assert len(result["events"]) == 42


def test_rnn_rejects_bad_sequence_length_and_weight_shape():
    for params in ({"sequence_type": "custom", "sequence": "1"}, {"matrix": "1 0\n0 1"}):
        with pytest.raises(InputError):
            execute(rnn.EXHIBITS[0], params, 42)


@pytest.mark.parametrize("module", [mlp, cnn, rnn])
def test_deep_learning_presets_have_consistent_trace_metrics(module):
    exhibit = module.EXHIBITS[0]
    for params in [{}, *exhibit.presets.values()]:
        run = execute(exhibit, params, 42)
        assert run["events"][-1]["metrics"] == run["result"]["metrics"]
        assert run["events"][-1]["event_type"] == "complete"
        source_file = exhibit.source()["file"]
        assert all(event["state"]["views"] and event["code_reference"]["file"] == source_file
                   for event in run["events"])
