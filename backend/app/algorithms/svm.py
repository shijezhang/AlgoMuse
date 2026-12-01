"""Train a two-class C-SVM and draw isolines of its fitted decision function."""

from collections import defaultdict

import numpy as np
from sklearn.svm import SVC

from ..core import Exhibit, InputError, Param, matrix, view

LINEAR = "-3 -1 0\n-2 2 0\n-1 -2 0\n-1 1 0\n1 -1 1\n2 -2 1\n2 2 1\n3 0 1"
XOR = "-3 -2 0\n-2 -3 0\n2 3 0\n3 2 0\n-3 2 1\n-2 3 1\n3 -2 1\n2 -3 1"
OVERLAP = LINEAR + "\n0.2 0 0\n-0.2 0 1"


def connect_segments(segments):
    """Join neighboring triangle crossings into continuous paths."""
    points = {}
    neighbors = defaultdict(dict)
    for a, b in segments:
        start, end = tuple(np.round(a, 10)), tuple(np.round(b, 10))
        if start == end:
            continue
        points[start], points[end] = a, b
        neighbors[start][end] = None
        neighbors[end][start] = None

    endpoints = [node for node, links in neighbors.items() if len(links) != 2]
    for start in [*endpoints, *neighbors]:
        while neighbors[start]:
            path, node = [points[start]], start
            while neighbors[node]:
                following = next(iter(neighbors[node]))
                del neighbors[node][following]
                del neighbors[following][node]
                node = following
                path.append(points[node])
                if len(neighbors[node]) != 1:
                    break
            yield path


def isolines(model, radius):
    """Interpolate crossings of a model-scored 49×49 grid inside triangles."""
    axis = np.linspace(-radius, radius, 49)
    x, y = np.meshgrid(axis, axis)
    grid = np.stack([x, y], axis=-1)
    scores = model.decision_function(grid.reshape(-1, 2)).reshape(x.shape)
    lines = []
    for level, name, group in [(0, "决策边界 f=0", 2), (-1, "类别 0 间隔 f=−1", 0), (1, "类别 1 间隔 f=+1", 1)]:
        # Keep only cells whose corners straddle this level.
        high = scores >= level
        count = sum(block.astype(int) for block in (high[:-1, :-1], high[1:, :-1], high[1:, 1:], high[:-1, 1:]))
        segments = []
        for r, c in np.argwhere((count > 0) & (count < 4)):
            ids = [(r, c), (r+1, c), (r+1, c+1), (r, c+1)]
            for triangle in [(0, 1, 2), (0, 2, 3)]:
                hits = []
                for a, b in zip(triangle, (*triangle[1:], triangle[0])):
                    start, stop = ids[a], ids[b]
                    if high[start] != high[stop]:
                        fraction = (level-scores[start])/(scores[stop]-scores[start])
                        hits.append(grid[start] + fraction*(grid[stop]-grid[start]))
                if len(hits) == 2:
                    segments.append(hits)
        lines.extend(dict(name=name, group=group, dash=level != 0, points=path, legend=i == 0)
                     for i, path in enumerate(connect_segments(segments)))
    return lines


def run(params, trace):
    entries = matrix(params["points"], 80, 3, bound=50)
    if entries.shape[1] != 3 or set(entries[:, 2]) != {0, 1}:
        raise InputError("每行需要 x y 类别，类别必须为 0 或 1，且至少各有一个点。")
    x, y = entries[:, :2], entries[:, 2].astype(int)
    radius = max(5, np.max(np.abs(x))*1.15)
    points = [{"x": a, "y": b, "group": label, "label": f"样本 {i+1} · 类别 {label}"}
              for i, ((a, b), label) in enumerate(zip(x, y))]

    def scatter(title, samples, **kwargs):
        return view("scatter", title, points=samples, domain=[-radius, radius, -radius, radius], equalAspect=True, **kwargs)

    trace.emit("标注样本", "读取二维标注数据；紫色为类别 0，绿色为类别 1。", {
        "points": x, "classes": y, "views": [scatter("二维训练数据", points)],
    }, {"样本数": len(y)})

    model = SVC(C=params["c"], kernel=params["kernel"], gamma=params["gamma"], tol=1e-6, max_iter=100_000)
    model.fit(x, y)
    trace.check()
    if model.fit_status_ != 0:
        raise InputError("求解器达到迭代上限。请减小 C 或简化输入点。")
    support = model.support_
    dual, intercept = model.dual_coef_[0], model.intercept_[0]
    scores, predictions = model.decision_function(x), model.predict(x)
    hinge = np.maximum(0, 1 - (2*y-1)*scores)
    weights = model.coef_[0] if params["kernel"] == "linear" else None
    norm = np.linalg.norm(weights) if weights is not None else 0
    width = 2/norm if norm > 1e-12 else None
    metrics = {"训练准确率": np.mean(predictions == y), "支持向量数": len(support),
               "截距 b": intercept, "平均 Hinge Loss": hinge.mean(), "线性分隔带宽度": width}
    marked = set(support)
    fitted = [{**point, "shape": "square" if i in marked else "circle",
               "label": f"{point['label']} · 预测 {predictions[i]} · f={scores[i]:.4g}"
                        + (" · 支持向量" if i in marked else "")} for i, point in enumerate(points)]
    model_state = dict(kernel=params["kernel"], c=params["c"], gamma=params["gamma"], weights=weights,
                       intercept=intercept, support_indices=support, support_vectors=model.support_vectors_, dual_coefficients=dual)
    coeffs = view("table", "模型参数", columns=["参数", "值"], rows=[
        ["C", params["c"]], ["γ（仅 RBF）", params["gamma"] if weights is None else None], ["b", intercept],
        ["w₀（线性）", None if weights is None else weights[0]], ["w₁（线性）", None if weights is None else weights[1]],
    ])
    trace.emit("拟合 SVM", "求解完成。方形是支持向量；核展开权重为带标签符号的双系数。", {
        **model_state, "views": [scatter("支持向量 · 方形标记", fitted), coeffs,
            view("table", "支持向量和双系数", columns=["样本", "x", "y", "yᵢαᵢ"], rows=[
                [int(i)+1, *x[i], value] for i, value in zip(support, dual)
            ])],
    }, metrics, event_type="fit")
    boundary = scatter("边界及间隔 · 方形为支持向量", fitted, lines=isolines(model, radius), legend=True)
    trace.emit("决策函数与预测", "网格由模型真实打分，插值得到 f=0 边界和 f=±1 间隔线。RBF 的间隔线表示函数值等高线。", {
        "decision_scores": scores, "predictions": predictions, "hinge_loss": hinge,
        "views": [boundary, view("table", "逐点预测与 Hinge Loss", columns=["样本", "真实", "预测", "决策值", "Hinge Loss"],
                                rows=list(zip(range(1,len(y)+1), y, predictions, scores, hinge)))],
    }, metrics, event_type="complete")
    return {**model_state, "decision_scores": scores, "predictions": predictions, "hinge_loss": hinge, "metrics": metrics}


EXHIBITS = [Exhibit(
    "svm", "machine-learning", "SVM 支持向量机", "Support Vector Machine",
    "编辑二维样本，比较线性和 RBF 核拟合的边界、间隔与支持向量。", "进阶",
    ["分类", "SVM", "RBF", "Kernel Trick", "Hinge Loss"],
    [
        Param("points", "二维标注样本", "points", LINEAR, "每行 x y 类别，类别为 0 或 1，最多 80 点。", options={"labeled": "true"}),
        Param("kernel", "核函数", "select", "linear", "线性适合线性可分数据；RBF 可以得到弯曲边界。",
              options={"linear": "Linear", "rbf": "RBF"}),
        Param("c", "惩罚参数 C", "number", 1., "越大越惩罚训练间隔违例。", .001, 1000),
        Param("gamma", "Gamma", "number", .5, "仅 RBF 生效，用于控制单个样本的影响范围。", .0001, 20),
    ], run, {"XOR · RBF": {"kernel": "rbf", "points": XOR, "gamma": .15}, "软间隔 · 重叠样本": {"points": OVERLAP, "c": .2}},
    compare_key="kernel", compare_options=('c', 'gamma'), preview="scatter",
)]
