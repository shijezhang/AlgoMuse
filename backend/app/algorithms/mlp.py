"""二维分类 MLP，使用 NumPy 手写全批量梯度和参数更新。"""

import numpy as np

from ..core import Exhibit, InputError, Param, matrix, view


DATASETS = {"xor": "XOR 四象限", "linear": "线性边界", "circles": "同心圆", "custom": "自定义点"}
ACTIVATIONS = {"tanh": "Tanh", "relu": "ReLU", "sigmoid": "Sigmoid"}
EXAMPLE = "-1 -1 0\n-1 1 1\n1 -1 1\n1 1 0"


def sigmoid(z):
    decay = np.exp(-np.abs(z))
    return np.where(z >= 0, 1 / (1 + decay), decay / (1 + decay))


def activation(z, name):
    if name == "relu":
        return np.maximum(0, z)
    if name == "sigmoid":
        return sigmoid(z)
    return np.tanh(z)


def activation_gradient(z, output, name):
    if name == "relu":
        return z > 0
    if name == "sigmoid":
        return output * (1 - output)
    return 1 - output**2


def forward(x, weights, biases, name):
    """计算每一层的预激活和激活值，最后一层使用 Sigmoid。"""
    pre_activations = []
    layers = [x]
    for i, (weight, bias) in enumerate(zip(weights, biases)):
        z = layers[-1] @ weight + bias
        pre_activations.append(z)
        layers.append(sigmoid(z) if i == len(weights) - 1 else activation(z, name))
    return pre_activations, layers


def cross_entropy(logits, y):
    return float(np.mean(np.logaddexp(0, np.where(y == 1, -logits, logits))))


def backward(y, weights, pre_activations, layers, name):
    """对二元交叉熵的均值求导，广播偏置对应沿样本轴求和。"""
    deltas = [None] * len(weights)
    dw = [None] * len(weights)
    db = [None] * len(weights)
    delta = (layers[-1] - y) / len(y)
    for i in reversed(range(len(weights))):
        deltas[i] = delta
        dw[i] = layers[i].T @ delta
        db[i] = delta.sum(axis=0)
        if i:
            delta = (delta @ weights[i].T) * activation_gradient(pre_activations[i - 1], layers[i], name)
    return dw, db, deltas


def gradient_check(x, y, weights, biases, name):
    z, layers = forward(x, weights, biases, name)
    dw, db, _ = backward(y, weights, z, layers, name)
    checks = []
    for layer, (weight, bias, dw_layer, db_layer) in enumerate(zip(weights, biases, dw, db)):
        for key, array, derivative in (("W", weight, dw_layer), ("b", bias, db_layer)):
            for flat_index in sorted({0, array.size // 2, array.size - 1}):
                index = np.unravel_index(flat_index, array.shape)
                before = array[index]
                epsilon = 1e-5
                array[index] = before + epsilon
                upper = cross_entropy(forward(x, weights, biases, name)[0][-1], y)
                array[index] = before - epsilon
                lower = cross_entropy(forward(x, weights, biases, name)[0][-1], y)
                array[index] = before
                numeric = (upper - lower) / (2 * epsilon)
                analytic = float(derivative[index])
                checks.append((f"{key}{layer + 1}[{', '.join(str(i) for i in index)}]", analytic,
                               numeric, abs(analytic - numeric)))
    return checks


def dataset(name, custom, rng):
    if name == "custom":
        data = matrix(custom, 96, 3, bound=20)
        if data.shape[1] != 3 or len(data) < 2 or set(data[:, 2]) != {0, 1}:
            raise InputError("每行输入 x y label，至少两行，label 为 0 或 1 且两类都存在。")
        return data[:, :2], data[:, 2:], None
    x = rng.uniform(-2, 2, size=(128, 2))
    if name == "xor":
        x = np.sign(x) * (0.42 + 0.79 * np.abs(x))
        y = (x[:, 0] * x[:, 1] < 0).astype(float)
    elif name == "linear":
        y = (x[:, 0] + 0.55 * x[:, 1] >= 0).astype(float)
    else:
        y = (np.linalg.norm(x, axis=1) > 1.45).astype(float)
    return x[:64], y[:64, None], (x[64:], y[64:, None])


def topology(layers, weights, deltas=None):
    nodes = []
    edges = []
    for level, values in enumerate(layers):
        for i, value in enumerate(values[0]):
            label = f"x{i + 1}" if level == 0 else f"h{level}.{i + 1}"
            if level == len(layers) - 1:
                label = "P(y=1)"
            detail = f"a={value:.3g}" if deltas is None or level == 0 else f"δ={deltas[level - 1][0, i]:.3g}"
            nodes.append({"id": f"{level}:{i}", "label": label, "detail": detail, "level": level,
                          "active": level > 0})
            if level:
                edges.extend({"from": f"{level - 1}:{j}", "to": f"{level}:{i}"}
                             for j in range(weights[level - 1].shape[0]))
    return view("tree", "首个样本的网络拓扑", nodes=nodes, edges=edges)


def decision_view(x, y, name):
    radius = max(float(np.abs(x).max()) + 0.25, 2.25)
    side = 14
    width = 2 * radius / side
    axis = -radius + width * (np.arange(side) + .5)
    a, b = np.meshgrid(axis, axis)
    grid_points = np.column_stack((a.ravel(), b.ravel()))
    sample = [{"x": a, "y": b, "group": int(label), "shape": "square" if label else "circle",
               "label": f"类别 {int(label)}，坐标 ({a:.3g}, {b:.3g})"}
              for (a, b), label in zip(x, y.ravel())]

    def plot(weights, biases):
        p = forward(grid_points, weights, biases, name)[1][-1].reshape(side, side)
        return view("scatter", "分类决策区域", points=sample, domain=[-radius, radius, -radius, radius],
                    regionGrid={"origin": [-radius, -radius], "step": [width, width],
                                "groups": (p >= .5).astype(int)})

    return plot


def history_view(history):
    series = [{"name": "训练 Loss", "points": [(i, item["Loss"]) for i, item in enumerate(history)]}]
    if "验证 Loss" in history[0]:
        series.append({"name": "验证 Loss", "points": [(i, item["验证 Loss"]) for i, item in enumerate(history)]})
    return view("line", "训练与验证 Loss", series=series, xLabel="更新次数", yLabel="交叉熵")


def run(params, trace):
    name = params["activation"]
    x, y, validation = dataset(params["dataset"], params["points"], trace.rng)
    units = [2] + [params["width"]] * params["layers"] + [1]
    weights = [trace.rng.normal(0, np.sqrt(2 / (li + lo)), size=(li, lo)) for li, lo in zip(units, units[1:])]
    biases = [np.zeros(lo) for lo in units[1:]]
    plot_decision = decision_view(x, y, name)
    checks = gradient_check(x, y, weights, biases, name)
    check_error = max(item[-1] for item in checks)
    trace.emit("初始化与梯度检查", "用中心差分核对初始化时的解析梯度。ReLU 在零附近可能跨过不可微点。", {
        "shape": units,
        "checks": checks,
        "views": [plot_decision(weights, biases),
                  view("table", "采样参数的数值梯度", columns=["参数", "解析梯度", "差分梯度", "绝对误差"], rows=checks)],
    }, {"梯度检查最大绝对误差": check_error})

    steps = params["steps"]
    history = []
    status = "达到训练步数"
    for epoch in range(steps + 1):
        trace.check()
        z, layers = forward(x, weights, biases, name)
        dw, db, deltas = backward(y, weights, z, layers, name)
        gradient_norm = float(np.sqrt(sum(np.sum(g**2) for g in [*dw, *db])))
        metrics = {"Loss": cross_entropy(z[-1], y),
                   "训练准确率": float(np.mean((layers[-1] >= 0.5) == y)),
                   "梯度范数": gradient_norm, "更新次数": epoch}
        if validation is not None:
            xv, yv = validation
            zv, av = forward(xv, weights, biases, name)
            metrics.update({"验证 Loss": cross_entropy(zv[-1], yv),
                            "验证准确率": float(np.mean((av[-1] >= 0.5) == yv))})
        history.append(metrics)
        next_weights = [w - params["rate"] * g for w, g in zip(weights, dw)]
        next_biases = [b - params["rate"] * g for b, g in zip(biases, db)]
        too_large = any(np.max(np.abs(a)) > 1e4 for a in [*next_weights, *next_biases])
        sampled = epoch in (0, 1, steps) or epoch % max(1, steps // 9) == 0
        if sampled or too_large:
            chart = plot_decision(weights, biases)
            curve = history_view(history)
            trace.emit("前向传播", f"全批量计算预测概率和交叉熵，当前 Loss 为 {metrics['Loss']:.5f}。网络标注来自首个样本。", {
                "sample": x[0], "label": y[0], "sample_logits": [item[0] for item in z],
                "sample_activations": [item[0] for item in layers],
                "views": [topology(layers, weights), chart, curve],
            }, metrics)
            trace.emit("反向传播", f"从输出层向输入方向传播链式梯度，参数梯度 L2 范数为 {gradient_norm:.4g}。", {
                "sample_deltas": [item[0] for item in deltas], "weight_gradient": dw, "bias_gradient": db,
                "views": [topology(layers, weights, deltas=deltas), *[
                    view("matrix", f"第 {i+1} 层权重梯度 ∂L/∂W", values=gradient, scale="diverging")
                    for i, gradient in enumerate(dw)
                ], chart, curve],
            }, metrics, event_type="backprop")
        if epoch == steps:
            break
        if too_large:
            status = "参数更新超出数值边界"
            break

        if sampled:
            next_z, next_layers = forward(x, next_weights, next_biases, name)
            next_metrics = {"Loss": cross_entropy(next_z[-1], y)}
            if validation is not None:
                zv, _ = forward(xv, next_weights, next_biases, name)
                next_metrics["验证 Loss"] = cross_entropy(zv[-1], yv)
            trace.emit("权重更新", "全批量梯度下降减去学习率乘参数梯度。决策区域使用更新后的权重和偏置。", {
                "weights_before": weights, "weights_after": next_weights,
                "biases_before": biases, "biases_after": next_biases, "step_size": params["rate"],
                "views": [plot_decision(next_weights, next_biases),
                          topology(next_layers, next_weights), history_view([*history, next_metrics])],
            }, {**next_metrics, "更新次数": epoch + 1}, event_type="weight_update")
        weights, biases = next_weights, next_biases

    final_metrics = {**history[-1], "初始 Loss": history[0]["Loss"], "停止条件": status,
                     "梯度检查最大绝对误差": check_error}
    trace.emit("训练结束", status + "。使用最后一次有效更新后的模型计算结果。", {
        "parameters": {"weights": weights, "biases": biases},
        "views": [plot_decision(weights, biases), topology(layers, weights), history_view(history)],
    }, final_metrics, event_type="complete")
    return {"metrics": final_metrics, "weights": weights, "biases": biases,
            "training_history": history, "sample_probability": layers[-1][0, 0]}


EXHIBITS = [Exhibit(
    "mlp", "deep-learning", "MLP 与反向传播", "Multilayer Perceptron",
    "训练一个小型分类网络，观察激活值、反向梯度和二维决策边界如何随参数更新变化。",
    "进阶", ["神经网络", "反向传播", "梯度检查", "分类"], [
        Param("dataset", "训练数据", "select", "xor", "生成的样本独立划分为训练集和验证集。", options=DATASETS),
        Param("points", "自定义二维数据", "points", EXAMPLE, "每行 x y label，标签为 0 或 1。选择自定义点后生效。"),
        Param("layers", "隐藏层数", "integer", 1, "每个隐藏层都使用同一种激活函数。", 1, 3, 1),
        Param("width", "每层隐藏维度", "integer", 6, "所有隐藏层使用相同的宽度。", 2, 8, 1),
        Param("activation", "隐藏层激活", "select", "tanh", "分类输出始终是 Sigmoid 概率。", options=ACTIVATIONS),
        Param("rate", "学习率", "number", 0.6, "每步用整个训练集的平均梯度更新一次。", 0.001, 2, 0.001),
        Param("steps", "更新次数", "integer", 160, "逐步计算，选取部分更新记录完整轨迹。", 1, 400, 1),
    ], run, {
        "XOR 非线性分类": {"dataset": "xor", "activation": "tanh"},
        "ReLU 线性分类": {"dataset": "linear", "activation": "relu", "layers": 2},
        "同心圆深层网络": {"dataset": "circles", "layers": 3, "width": 8, "steps": 300},
        "四个手工样本": {"dataset": "custom", "points": EXAMPLE},
    }, "activation", "scatter",
)]
