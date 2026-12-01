"""二维协方差 PCA，显式展示中心化、特征分解、投影和重构。"""

import numpy as np

from ..core import Exhibit, InputError, Param, matrix, view


DEFAULT_POINTS = """-4 -1.1
-3.8 -0.4
-3.3 -0.7
-2.8 -0.3
-2.2 0.7
-1.9 0.3
-1.4 1.2
-1 1.6
-0.6 1.0
0 2.0
0.4 2.3
0.7 1.7
1 2.8
1.4 2.3
1.7 3.1
2.2 3.8
2.6 3.0
3.2 4.1
3.6 3.9
4 4.8"""
ISOTROPIC = """-2 0
2 0
0 -2
0 2
-1 -1
-1 1
1 -1
1 1"""
COLLINEAR = """-2 -1
-1 0
0 1
1 2
2 3"""


def principal_axes(covariance):
    # 对实对称协方差矩阵做特征分解，eigh 返回正交列向量。
    eigenvalues, vectors = np.linalg.eigh(covariance)
    eigenvalues = np.maximum(eigenvalues[::-1], 0.)
    vectors = vectors[:, ::-1]
    for i, direction in enumerate(vectors.T):
        if direction[np.argmax(np.abs(direction))] < 0:
            vectors[:, i] *= -1
    return eigenvalues, vectors


def dots(points, group, label, shape="circle"):
    return [
        {"x": x, "y": y, "group": group, "shape": shape, "label": f"{label} {i + 1} · ({x:.4g}, {y:.4g})"}
        for i, (x, y) in enumerate(points)
    ]


def directions(center, component_matrix, radius):
    return [
        {"name": f"PC{i + 1}", "points": [center - radius * v, center + radius * v]}
        for i, v in enumerate(component_matrix.T)
    ]


def plot(title, points, lines=(), overlays=()):
    return view("scatter", title, points=[*dots(points, 0, "样本"), *overlays], lines=list(lines), equalAspect=True)


def run(params, trace):
    points = matrix(params["points"], 100, 2, bound=100)
    if points.shape[1] != 2 or len(points) < 2:
        raise InputError("PCA 需要 2–100 个二维样本，每行两个坐标。")
    if params["jitter"]:
        points = points + trace.rng.normal(0., params["jitter"], size=points.shape)
    data_metrics = {"样本数": len(points), "原始特征维度": 2}
    trace.emit("原始数据", "输入或预设提供二维坐标。启用扰动时由随机种子生成高斯噪声。",
               {"points": points, "views": [plot("原始样本", points)]}, data_metrics)

    mean = points.mean(axis=0)
    centered = points - mean
    radius = max(0.25, float(np.linalg.norm(centered, axis=1).max()))
    mean_dot = dots(np.array([mean]), 1, "均值", "square")
    trace.emit(
        "中心化",
        f"均值为 ({mean[0]:.4g}, {mean[1]:.4g})。逐列减去均值，使平移后的样本均值为零。",
        {"mean": mean, "centered": centered, "views": [
            plot("中心化样本", centered), plot("原始样本与均值", points, overlays=mean_dot),
        ]}, data_metrics,
    )

    covariance = centered.T @ centered / (len(points) - 1)
    cov_chart = view("matrix", "样本协方差 C", values=covariance,
                     rows=["x", "y"], columns=["x", "y"], scale="diverging")
    trace.emit(
        "协方差矩阵", "对中心化数据计算 XᵀX/(n−1)。对角为样本方差，非对角描述两个坐标是否共同变化。",
        {"covariance": covariance, "views": [cov_chart, plot("中心化样本", centered)]},
        {**data_metrics, "总样本方差": float(np.trace(covariance))},
    )

    eigenvalues, vectors = principal_axes(covariance)
    total = float(eigenvalues.sum())
    ratios = (eigenvalues / total).tolist() if total > 0 else [None, None]
    eig_charts = [
        view("matrix", "特征向量矩阵 U", values=vectors, rows=["x", "y"], columns=["PC1", "PC2"],
             scale="diverging"),
        view("bars", "特征值 · 各主成分方差", values=eigenvalues, labels=["PC1", "PC2"]),
    ]
    if total > 0:
        eig_charts.append(view("bars", "解释方差比例", values=ratios, labels=["PC1", "PC2"]))
    trace.emit(
        "特征值分解", "按特征值由大到小排列正交特征向量，PC1 对应方差最大的方向。"
        + ("总方差为零，解释方差比例无定义。" if total == 0 else ""),
        {"eigenvalues": eigenvalues, "components": vectors, "explained_variance_ratio": ratios, "views": [
            plot("主成分方向 · 中心化坐标", centered, directions(np.zeros(2), vectors, radius)), *eig_charts,
        ]}, {**data_metrics, "PC1 方差": eigenvalues[0], "PC2 方差": eigenvalues[1]},
    )

    k = params["components"]
    retained = vectors[:, :k]
    scores = centered @ retained
    reconstruction = scores @ retained.T + mean
    squared_errors = np.sum((points - reconstruction) ** 2, axis=1)
    mse = float(squared_errors.mean())
    captured = float(eigenvalues[:k].sum() / total) if total > 0 else None
    # 大样本仍保留所有重构点，只画误差最大的 16 条线，避免画布拥挤。
    residual_indices = np.argsort(-squared_errors, kind="stable")[:16]
    residuals = [
        {"name": f"样本 {i + 1} 残差", "points": [points[i], reconstruction[i]]}
        for i in residual_indices if squared_errors[i] > 1e-24
    ]
    embedded = scores if k == 2 else np.column_stack((scores[:, 0], np.zeros(len(scores))))
    metrics = {**data_metrics, "保留主成分": k, "累计解释方差比例": captured,
               "平均平方重构误差": mse, "总样本方差": total}
    trace.emit(
        "投影与重构",
        f"保留 {k} 个主成分。在原始平面中，圆形为样本、方形为重构，最多标出 16 条残差线。",
        {"scores": scores, "reconstruction": reconstruction, "squared_errors": squared_errors, "views": [
            plot("投影与残差 · 原始平面", points, [
                *directions(mean, retained, radius), *residuals,
            ], dots(reconstruction, 1, "重构", "square")),
            plot("降维得分 · PC1、PC2" if k == 2 else "一维降维得分 · 横轴 PC1", embedded),
            cov_chart, *eig_charts,
        ]}, metrics, event_type="complete",
    )
    return {
        "mean": mean, "covariance": covariance, "eigenvalues": eigenvalues, "components": vectors,
        "explained_variance_ratio": ratios, "scores": scores, "reconstruction": reconstruction,
        "squared_errors": squared_errors, "metrics": metrics,
    }


EXHIBITS = [Exhibit(
    "pca", "machine-learning", "PCA 主成分分析", "Principal Component Analysis",
    "用二维样本拆解中心化、协方差和特征值，再观察投影方向与重构误差。",
    "进阶", ["线性代数", "降维", "特征值", "解释方差"], [
        Param("points", "二维样本", "points", DEFAULT_POINTS,
              "每行输入 x y，坐标绝对值不超过 100。通过散点编辑器改变分布。"),
        Param("components", "保留主成分数", "integer", 1, "保留一个主成分时投影到直线上。", 1, 2, 1),
        Param("jitter", "高斯扰动标准差", "number", 0., "给每个坐标加入独立零均值噪声，0 表示使用原值。",
              0., 5., 0.05),
    ], run, {
        "强相关数据": {"points": DEFAULT_POINTS},
        "理想共线": {"points": COLLINEAR},
        "各向同性": {"points": ISOTROPIC},
        "加入噪声": {"jitter": 1.1},
        "保留二维": {"components": 2},
    }, "components", "scatter",
)]
