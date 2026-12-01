"""Compare normalization axes on a small batch of token features."""

import numpy as np

from ..core import Exhibit, InputError, Param, numbers, view


def feature_values(text, width, name):
    values = numbers(text, width, bound=10_000)
    if len(values) not in {1, width}:
        raise InputError(f"{name}需要一个广播值或 {width} 个特征值。")
    return np.broadcast_to(values, (width,))


def normalize(x, method, epsilon, scale, bias, frozen=None):
    axes = (0, 1) if method == "batch" else (2,)
    mean = x.mean(axis=axes, keepdims=True)
    variance = x.var(axis=axes, keepdims=True)
    mean_square = np.mean(x**2, axis=axes, keepdims=True)
    if frozen is not None:
        mean, variance = (value.reshape(1, 1, -1) for value in frozen)
        mean_square = variance + mean**2
    rms = np.sqrt(mean_square)
    if method == "rms":
        output = scale * x / np.sqrt(mean_square + epsilon)
    else:
        output = scale * (x - mean) / np.sqrt(variance + epsilon) + bias
    return output, dict(mean=mean, variance=variance, rms=rms, axes=axes)


def run(params, trace):
    shape = numbers(params["shape"], 3, integer=True, bound=8)
    if len(shape) == 2:
        shape.insert(1, 1)
    if len(shape) != 3 or min(shape) < 1 or np.prod(shape) > 256:
        raise InputError("维度需要为 B F 或 B T F，各轴为 1–8，且总元素数最多 256。")
    b, t, f = shape
    values = numbers(params["tensor"], 256, bound=10_000)
    if len(values) != b*t*f:
        raise InputError(f"当前维度需要 {b*t*f} 个元素，已输入 {len(values)} 个。")
    x = np.array(values).reshape(shape)
    scale = feature_values(params["scale"], f, "Scale")
    bias = feature_values(params["bias"], f, "Bias")
    frozen = None
    if params["mode"] == "inference":
        mean = feature_values(params["running_mean"], f, "运行均值")
        variance = feature_values(params["running_variance"], f, "运行方差")
        if np.any(variance < 0):
            raise InputError("运行方差必须大于或等于 0。")
        frozen = (mean, variance)
    rows = [f"B{i} / T{j}" for i in range(b) for j in range(t)]
    cols = [f"F{i}" for i in range(f)]

    def heatmap(title, array, **style):
        return view("matrix", title, values=array.reshape(-1, f), rows=rows, columns=cols, **style)

    source = heatmap("输入张量 · B×T 行、F 列", x)
    trace.emit("输入与归约轴", "每行是一个 Token。BatchNorm 沿同一列聚合批次和位置；LayerNorm 与 RMSNorm 逐行聚合特征。", {
        "shape": shape, "input": x, "views": [source],
    }, {"张量元素": x.size})

    outputs, statistics = {}, {}
    names = {"batch": "BatchNorm", "layer": "LayerNorm", "rms": "RMSNorm"}
    for method, name in names.items():
        batch_stats = frozen if method == "batch" else None
        output, stats = normalize(x, method, params["epsilon"], scale, bias, batch_stats)
        outputs[method], statistics[method] = output, stats
        labels = cols if method == "batch" else rows
        stat_rows = list(zip(labels, stats["mean"].ravel(), stats["variance"].ravel(), stats["rms"].ravel()))
        active = [[i, 0] for i in range(b*t)] if method == "batch" else [[0, i] for i in range(f)]
        trace.emit(name, {
            "batch": "每个特征使用冻结运行统计量。" if batch_stats is not None else "高亮首个特征归约组，训练时为 B、T 轴上的当前批次统计量。",
            "layer": "高亮首个 Token 归约组，减去该行均值，再除以加 Epsilon 的方差平方根。",
            "rms": "沿每行计算均方根。输出仅使用 Scale，Bias 不参与；均值、方差仅供观察。",
        }[method], {"output": output, **stats, "views": [
            heatmap(source["title"], x, active=active), heatmap(name + " 输出", output),
            view("table", name + " 归约统计量", columns=["归约组", "均值", "方差", "RMS"], rows=stat_rows),
        ]}, {"输出均值": output.mean(), "输出标准差": output.std()}, event_type="normalization")

    arrays = [x, *outputs.values()]
    low, high = min(a.min() for a in arrays), max(a.max() for a in arrays)
    edges = np.linspace(low, high, 13) if low != high else np.linspace(low-1, high+1, 13)
    centers = (edges[:-1] + edges[1:])/2
    distribution = view("line", "输入与三种输出 · 共用分箱", xLabel="特征值", yLabel="频数", series=[
        {"name": label, "points": list(zip(centers, np.histogram(a, edges)[0]))}
        for label, a in zip(["输入", *names.values()], arrays)
    ])
    metrics = {f"{name} 输出标准差": outputs[key].std() for key, name in names.items()}
    trace.emit("分布对比", "所有直方频数沿相同数值区间分箱，可切换查看具体输出矩阵。", {
        "views": [distribution, source, *[heatmap(names[key] + " 输出", value) for key, value in outputs.items()]],
        "bin_edges": edges,
    }, metrics, event_type="complete")
    return {"shape": shape, "outputs": outputs, "statistics": statistics, "metrics": metrics}


EXHIBITS = [Exhibit(
    "normalization", "deep-learning", "归一化机制", "Normalization",
    "用同一张量比较 BatchNorm、LayerNorm 和 RMSNorm 的归约轴与输出分布。", "进阶",
    ["BatchNorm", "LayerNorm", "RMSNorm", "Transformer", "张量"],
    [
        Param("shape", "张量维度", "text", "2 2 3", "B T F，或 B F（T=1）。"),
        Param("tensor", "输入张量", "textarea", "1 4 8\n2 5 9\n3 7 10\n4 8 13", "按 B、T、F 顺序填入，空格或逗号分隔。"),
        Param("mode", "BatchNorm 阶段", "select", "training", "仅 BatchNorm 依赖训练或推理统计量。",
              options={"training": "训练 · 当前批次", "inference": "推理 · 冻结统计量"}),
        Param("epsilon", "Epsilon", "number", 1e-5, "加到方差或均方根的平方内。", 1e-12, 1),
        Param("scale", "Scale", "text", "1", "三个方法共用。可广播或逐特征指定。"),
        Param("bias", "Bias", "text", "0", "仅 BatchNorm 与 LayerNorm 使用。"),
        Param("running_mean", "运行均值", "text", "2 5 8", "仅用于 BatchNorm 推理，模拟训练期保存的均值。"),
        Param("running_variance", "运行方差", "text", "1 4 9", "仅用于 BatchNorm 推理，可使用单值或逐特征指定。"),
    ], run, {"推理统计量偏移": {"mode": "inference"}, "单 Token": {"shape": "1 3", "tensor": "2 5 9"}},
    compare_key="mode", preview="line",
)]
