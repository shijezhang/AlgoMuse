"""Vanilla RNN 标量序列展开，手写终点回归的 BPTT。"""

import numpy as np

from ..core import Exhibit, InputError, Param, matrix, numbers, view


ACTIVATIONS = {"tanh": "Tanh", "relu": "ReLU", "linear": "线性"}
SEQUENCES = {"sine": "正弦序列", "impulse": "脉冲", "random": "随机序列", "custom": "自定义序列"}


def activate(z, name):
    if name == "linear":
        return z
    if name == "relu":
        return np.maximum(z, 0)
    return np.tanh(z)


def activate_derivative(z, h, name):
    if name == "linear":
        return np.ones_like(z)
    if name == "relu":
        return (z > 0).astype(float)
    return 1 - h**2


def forward(sequence, recurrent, incoming, outgoing, bias, name):
    states = [np.zeros_like(incoming)]
    preactivations = []
    outputs = []
    for x in sequence:
        z = recurrent @ states[-1] + incoming * x + bias
        h = activate(z, name)
        preactivations.append(z)
        states.append(h)
        outputs.append(float(outgoing @ h))
    return np.array(states), np.array(preactivations), np.array(outputs)


def bptt(sequence, recurrent, incoming, outgoing, zs, states, prediction, target, name):
    """Loss 只在终点定义，因此早期的梯度完全来自递归连接。"""
    hidden_gradients = np.zeros_like(states)
    hidden_gradients[-1] = (prediction - target) * outgoing
    deltas = np.zeros_like(zs)
    inputs_gradient = np.zeros(len(sequence))
    dw = np.zeros_like(recurrent)
    du = np.zeros_like(incoming)
    db = np.zeros_like(incoming)
    for i in reversed(range(len(sequence))):
        deltas[i] = hidden_gradients[i + 1] * activate_derivative(zs[i], states[i + 1], name)
        hidden_gradients[i] = recurrent.T @ deltas[i]
        dw += np.outer(deltas[i], states[i])
        du += deltas[i] * sequence[i]
        db += deltas[i]
        inputs_gradient[i] = incoming @ deltas[i]
    return {"hidden": hidden_gradients, "delta": deltas, "inputs": inputs_gradient,
            "recurrent": dw, "incoming": du, "outgoing": (prediction - target) * states[-1], "bias": db}


def chart(sequence, states, outputs, end, gradients=None, start=None):
    visible = [{"label": f"t={i + 1}",
                "detail": f"x={sequence[i]:.3g}, ‖h‖={np.linalg.norm(states[i + 1]):.3g}, y={outputs[i]:.3g}",
                "active": i == (start if start is not None else end - 1)} for i in range(end)]
    if not visible:
        visible = [{"label": "t=0", "detail": "零初始状态", "active": True}]
    gradients_series = []
    if gradients is not None:
        first = start if start is not None else 0
        norms = np.linalg.norm(gradients[first:], axis=1)
        gradients_series.append({"name": "‖∂L / ∂hₜ‖₂", "points": list(enumerate(norms, start=first))})
    return [
        view("flow", "序列展开", items=visible),
        view("line", "输入与输出序列", series=[
            {"name": "输入 xₜ", "points": list(enumerate(sequence[:end], 1))},
            {"name": "输出 yₜ", "points": list(enumerate(outputs[:end], 1))},
        ], xLabel="时间步", yLabel="数值"),
        view("matrix", "隐藏状态 hₜ", values=states[:end + 1],
             rows=[f"t={i}" for i in range(end + 1)],
             columns=[f"h{i + 1}" for i in range(states.shape[1])], scale="diverging"),
        view("line", "BPTT 隐藏梯度", series=gradients_series, xLabel="时间步", yLabel="L2 范数"),
    ]


def run(params, trace):
    size = params["hidden"]
    length = params["length"]
    name = params["activation"]
    sequence_name = params["sequence_type"]
    if sequence_name == "custom":
        sequence = np.array(numbers(params["sequence"], 28, bound=5))
        if len(sequence) != length:
            raise InputError("自定义输入数值数量必须等于序列长度。")
    elif sequence_name == "impulse":
        sequence = np.zeros(length)
        sequence[0] = 1
    elif sequence_name == "random":
        sequence = trace.rng.uniform(-1, 1, length)
    else:
        sequence = np.sin(np.arange(length) * 0.6 + 0.5)

    if params["matrix"].strip():
        recurrent = matrix(params["matrix"], size, size, bound=3)
        if recurrent.shape != (size, size):
            raise InputError(f"循环权重矩阵必须为 {size}×{size}。")
    else:
        base = np.eye(size)
        if params["matrix_type"] == "dense":
            base, r = np.linalg.qr(trace.rng.normal(size=(size, size)))
            base = base * np.where(np.diag(r) < 0, -1, 1)
        recurrent = params["recurrent_scale"] * base

    incoming = trace.rng.normal(0, params["input_scale"] / np.sqrt(size), size)
    outgoing = trace.rng.normal(0, params["output_scale"] / np.sqrt(size), size)
    bias = np.full(size, params["bias"])
    states, zs, outputs = forward(sequence, recurrent, incoming, outgoing, bias, name)
    trace.emit("初始化状态", f"隐藏维度为 {size}，各时间步共享权重和偏置。", {
        "recurrent_weights": recurrent, "input_weights": incoming, "readout_weights": outgoing, "bias": bias,
        "views": chart(sequence, states, outputs, 0) + [view("matrix", "循环权重矩阵", values=recurrent, scale="diverging")],
    }, {"隐藏维度": size, "序列长度": length})
    for i, (x, z, output) in enumerate(zip(sequence, zs, outputs)):
        trace.emit("前向展开", f"第 {i + 1} 步将当前输入和上一隐藏状态相加后激活，读出值为 {output:.5g}。", {
            "time": i + 1, "x": x, "h_previous": states[i], "input_contribution": incoming * x,
            "recurrent_contribution": recurrent @ states[i], "bias": bias, "pre_activation": z,
            "h": states[i + 1], "output": output, "views": chart(sequence, states, outputs, i + 1),
        }, {"时间步": i + 1, "隐藏状态范数": np.linalg.norm(states[i + 1]), "输出": output})

    target = params["target"]
    loss = .5 * (outputs[-1] - target)**2
    grads = bptt(sequence, recurrent, incoming, outgoing, zs, states, outputs[-1], target, name)
    for i in reversed(range(length)):
        trace.emit("沿时间反向传播", f"从第 {i + 1} 步向第 {i} 步传播：先乘激活导数，再乘循环权重转置。", {
            "time": i + 1, "target": target, "hidden_gradient": grads["hidden"][i + 1],
            "activation_derivative": activate_derivative(zs[i], states[i + 1], name),
            "delta": grads["delta"][i], "previous_hidden_gradient": grads["hidden"][i],
            "recurrent_gradient_contribution": np.outer(grads["delta"][i], states[i]),
            "input_gradient": grads["inputs"][i],
            "views": chart(sequence, states, outputs, length, grads["hidden"], start=i),
        }, {"Loss": loss, "当前隐藏梯度范数": np.linalg.norm(grads["hidden"][i + 1]),
             "上一步隐藏梯度范数": np.linalg.norm(grads["hidden"][i])})

    first_norm = float(np.linalg.norm(grads["hidden"][0]))
    last_norm = float(np.linalg.norm(grads["hidden"][-1]))
    metrics = {"Loss": loss, "终点输出": outputs[-1], "终点目标": target,
               "初始状态梯度范数": first_norm, "末尾状态梯度范数": last_norm,
               "初始/末尾梯度范数": first_norm / last_norm if last_norm else None,
               "循环权重梯度范数": np.linalg.norm(grads["recurrent"])}
    views = chart(sequence, states, outputs, length, grads["hidden"])
    trace.emit("BPTT 完成", "各时间步对共享权重的梯度贡献已经求和。可切换隐藏梯度曲线检查梯度传播。", {
        "views": [views[3], *views[:3]], "hidden_gradients": grads["hidden"], "input_gradients": grads["inputs"],
        "parameter_gradients": {key: grads[key] for key in ("recurrent", "incoming", "outgoing", "bias")},
    }, metrics, event_type="complete")
    return {"metrics": metrics, "outputs": outputs, "states": states, "gradients": grads}


EXHIBITS = [Exhibit(
    "rnn", "deep-learning", "RNN 序列展开", "Vanilla Recurrent Neural Network",
    "逐时间步计算隐藏状态，并反向追踪终点损失如何沿同一组循环权重传递。",
    "进阶", ["RNN", "BPTT", "梯度消失", "梯度爆炸"], [
        Param("length", "序列长度", "integer", 12, "每次处理一个标量输入。", 2, 28, 1),
        Param("sequence_type", "输入序列", "select", "sine", "选择可复现实验数据。", options=SEQUENCES),
        Param("sequence", "自定义序列数值", "text", "1 0 0 0", "逗号或空格分隔，数量与序列长度相同，数值绝对值不超过 5。"),
        Param("hidden", "隐藏维度", "integer", 3, "隐藏状态是固定长度的向量。", 1, 8, 1),
        Param("activation", "隐藏层激活", "select", "tanh", "线性激活便于隔离循环矩阵对梯度的影响。", options=ACTIVATIONS),
        Param("matrix_type", "循环矩阵形状", "select", "diagonal", "稠密来源于种子生成的正交矩阵。", options={
            "diagonal": "缩放单位矩阵", "dense": "缩放正交矩阵"}),
        Param("recurrent_scale", "循环权重尺度", "number", 0.75, "乘以单位矩阵或正交矩阵。自定义矩阵优先。", 0, 3, 0.01),
        Param("matrix", "自定义循环权重", "textarea", "", "可留空。每行一个向量，行列数都等于隐藏维度，数值绝对值不超过 3。"),
        Param("input_scale", "输入权重尺度", "number", 0.65, "控制一组随机输入权重的标准差。", 0, 3, 0.05),
        Param("output_scale", "读出权重尺度", "number", 1, "控制把隐藏状态映射为标量输出的权重。", 0, 3, 0.05),
        Param("bias", "循环偏置", "number", 0, "每个隐藏单元使用相同偏置。", -3, 3, 0.05),
        Param("target", "末尾回归目标", "number", 1, "仅对序列的最后一个输出计算平方误差。", -5, 5, 0.1),
    ], run, {
        "线性梯度衰减": {"sequence_type": "impulse", "activation": "linear", "recurrent_scale": 0.55, "length": 20},
        "线性梯度放大": {"sequence_type": "impulse", "activation": "linear", "recurrent_scale": 1.4, "length": 20},
        "Tanh 饱和": {"sequence_type": "sine", "activation": "tanh", "recurrent_scale": 1.4, "bias": 2.5},
        "自定义四步": {"sequence_type": "custom", "length": 4, "sequence": "1 0 -0.8 0.2"},
    }, "activation", "line",
)]
