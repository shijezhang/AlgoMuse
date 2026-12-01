"""二维 Lloyd K-Means 与 Arthur–Vassilvitskii D² 初始化。"""

import numpy as np

from ..core import Exhibit, InputError, Param, matrix, view


DEFAULT_POINTS = """-4.5 -1.3
-4.0 -2.4
-3.7 -0.6
-3.5 -1.7
-2.8 -2.4
-2.5 -1.1
-2.2 -1.8
-1.8 -0.4
-1.5 2.3
-1.1 3.4
-0.5 2.0
-0.2 3.6
0.2 2.6
0.7 3.5
1.1 2.1
0.6 1.0
2.0 -1.5
2.3 -2.7
2.8 -1.2
3.1 -2.1
3.5 -0.7
3.8 -2.4
4.3 -1.9
4.5 -0.7"""
CROWDED = """-4 0
-3.2 0.5
-2.8 0
-2.5 -1
-1.8 -0.2
-1.0 0.6
-0.8 0.5
-0.2 -0.8
0.5 0.7
0.8 -0.5
1 -1
1.5 0.3
2.1 0.2
3.1 0.2
3.4 0.6
4 -1.1"""
METHODS = {"random": "随机初始化", "plus-plus": "K-Means++"}


def squared_distances(points, centers):
    differences = points[:, None, :] - centers[None, :, :]
    return np.sum(differences * differences, axis=2)


def assign(points, centers):
    distances = squared_distances(points, centers)
    labels = np.argmin(distances, axis=1)
    inertia = distances[np.arange(len(points)), labels].sum()
    return labels, distances, float(inertia)


def plot(points, centers, labels=None):
    samples = [
        {"x": x, "y": y, "group": int(labels[i]) if labels is not None else 5,
         "label": f"样本 {i + 1} · ({x:.3g}, {y:.3g})" +
         (f" · 簇 {int(labels[i]) + 1}" if labels is not None else "")}
        for i, (x, y) in enumerate(points)
    ]
    samples.extend(
        {"x": x, "y": y, "group": i, "shape": "centroid",
         "label": f"质心 {i + 1} · ({x:.3g}, {y:.3g})"}
        for i, (x, y) in enumerate(centers)
    )
    return view("scatter", "聚类分布 · 圆形样本、方形质心", points=samples)


def inertia_plot(history):
    return view("line", "Inertia 随迭代变化", series=[
        {"name": "Inertia", "points": list(enumerate(history))},
    ], xLabel="完成的质心更新次数", yLabel="平方距离和")


def initialize(points, k, method, trace):
    selected = []
    for i in range(k):
        # K-Means++ 在样本层计算 D² 权重。重合点保留各自的抽样权重。
        if i and method == "plus-plus":
            weights = squared_distances(points, points[selected]).min(axis=1)
        else:
            weights = np.ones(len(points))
            for index in selected:
                weights[np.all(points == points[index], axis=1)] = 0
        probabilities = weights / weights.sum()
        index = int(trace.rng.choice(len(points), p=probabilities))
        selected.append(index)
        centers = points[selected]
        trace.emit(
            "质心初始化",
            f"选择样本 {index + 1} 作为质心 {i + 1}，抽样概率为 {probabilities[index]:.2%}。",
            {"sample": index + 1, "centers": centers, "sampling_probability": probabilities, "views": [
                plot(points, centers),
                view("bars", "本次各样本被选为质心的概率", values=probabilities, active=[index]),
            ]},
            {"已选质心": i + 1, "样本数": len(points)},
        )
    return points[selected]


def run(params, trace):
    points = matrix(params["points"], 100, 2, bound=100)
    k = params["k"]
    if points.shape[1] != 2 or len(points) < 2:
        raise InputError("请输入 2–100 个二维点，每行两个坐标。")
    if len(np.unique(points, axis=0)) < k:
        raise InputError("不同坐标的样本数量必须至少等于 K。")
    centers = initialize(points, k, params["method"], trace)
    labels, distances, inertia = assign(points, centers)
    history = [inertia]
    converged = False
    for iteration in range(1, params["iterations"] + 1):
        trace.check()
        counts = np.bincount(labels, minlength=k)
        trace.emit(
            "分配样本",
            "每个样本归入平方欧氏距离最小的质心。距离相同时选择编号较小的簇。",
            {"centers": centers, "labels": labels, "cluster_sizes": counts, "views": [
                plot(points, centers, labels), inertia_plot(history),
                view("matrix", "样本到各质心的平方距离", values=distances,
                     columns=[f"簇 {i + 1}" for i in range(k)],
                     active=[[i, int(label)] for i, label in enumerate(labels)]),
            ]}, {"Inertia": inertia, "迭代次数": iteration - 1},
        )
        # 若某一簇没有分配到样本，保留旧质心，确保更新不会增加目标。
        previous = centers
        centers = np.array([points[labels == i].mean(axis=0) if count else previous[i]
                            for i, count in enumerate(counts)])
        next_labels, distances, inertia = assign(points, centers)
        history.append(inertia)
        converged = np.array_equal(next_labels, labels)
        shift = float(np.linalg.norm(centers - previous, axis=1).max())
        trace.emit(
            "更新质心",
            "用簇内坐标均值更新质心。图中仍显示本轮用于计算均值的分配，曲线按新质心重新求最近距离。",
            {"previous_centers": previous, "centers": centers, "labels": labels,
             "cluster_sizes": counts, "empty_clusters": np.flatnonzero(counts == 0) + 1,
             "views": [plot(points, centers, labels), inertia_plot(history)]},
            {"重新分配后的 Inertia": inertia, "最大质心位移": shift, "迭代次数": iteration},
            event_type="centroid_update",
        )
        labels = next_labels
        if converged:
            break

    metrics = {
        "Inertia": inertia, "初始 Inertia": history[0], "迭代次数": iteration,
        "样本数": len(points), "非空簇": len(np.unique(labels)), "K": k,
        "结束条件": "分配稳定" if converged else "达到迭代上限",
    }
    trace.emit(
        "聚类结果", "按最终质心计算最近分配与 Inertia。",
        {"centers": centers, "labels": labels, "views": [plot(points, centers, labels), inertia_plot(history)]},
        metrics, event_type="complete",
    )
    return {"centers": centers, "labels": labels, "history": history, "metrics": metrics}


EXHIBITS = [Exhibit(
    "k-means", "machine-learning", "K-Means 聚类", "K-Means Clustering",
    "编辑二维样本，观察质心初始化、样本分配和均值更新如何改变聚类结果。",
    "入门", ["无监督学习", "聚类", "K-Means++"], [
        Param("points", "二维样本", "points", DEFAULT_POINTS,
              "每行输入 x y，可用散点编辑器添加和删除点。坐标绝对值不超过 100。"),
        Param("k", "聚类数量 K", "integer", 3, "必须有至少 K 个坐标不同的样本。", 1, 6, 1),
        Param("method", "初始化方法", "select", "plus-plus", "比较均匀随机抽样与按 D² 加权抽样。",
              options=METHODS),
        Param("iterations", "最大迭代次数", "integer", 20, "分配稳定时提前结束。", 1, 50, 1),
    ], run, {
        "三个分离的簇": {"k": 3, "method": "plus-plus"},
        "随机质心": {"method": "random"},
        "形状重叠": {"points": CROWDED, "k": 3},
        "欠分割": {"k": 2},
    }, "method", "scatter",
)]
