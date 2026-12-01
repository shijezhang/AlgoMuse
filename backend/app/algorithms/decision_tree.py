"""二维二分类决策树，显式计算候选阈值与加权不纯度。"""

from dataclasses import dataclass

import numpy as np

from ..core import Exhibit, InputError, Param, matrix, view


CRITERIA = {"gini": "Gini Impurity", "entropy": "Entropy"}
AXES = ("x", "y")

# 为过拟合实验加入少量标签翻转，使完美拟合训练数据不等于学到分类规则。
FLIPPED = {(-3, 2), (-2, -1), (-2, 1), (0, -2), (1, -1), (2, -3), (2, 2), (3, -1)}
DEFAULT_POINTS = "\n".join(
    f"{x} {y} {int((x + 0.35 * y >= 0) != ((x, y) in FLIPPED))}"
    for x in range(-3, 4) for y in range(-3, 4)
)
XOR_POINTS = "\n".join(
    f"{x} {y} {int((x > 0) != (y > 0))}"
    for x in (-3, -2, -1, 1, 2, 3) for y in (-3, -2, -1, 1, 2, 3)
)


@dataclass(frozen=True)
class Split:
    axis: int
    threshold: float
    left: tuple[int, int]
    right: tuple[int, int]
    weighted: float
    gain: float


@dataclass
class Node:
    id: str
    depth: int
    bounds: tuple[float, float, float, float]
    counts: tuple[int, int]
    prediction: int
    impurity: float
    split: Split | None = None


def impurity(counts, criterion):
    probabilities = np.array(counts, dtype=float) / sum(counts)
    if criterion == "gini":
        return float(1 - probabilities @ probabilities)
    positive = probabilities[probabilities > 0]
    return -float(positive @ np.log2(positive))


def candidate_splits(points, labels, min_leaf, criterion):
    n = len(points)
    totals = np.bincount(labels, minlength=2)
    parent = impurity(totals, criterion)
    candidates = []
    for axis in range(2):
        order = np.argsort(points[:, axis], kind="stable")
        values = points[order, axis]
        # 前缀正类计数使每个阈值的左右样本分布可在常数时间取得。
        positives = np.cumsum(labels[order])
        for i in range(min_leaf, n - min_leaf + 1):
            low, high = map(float, (values[i - 1], values[i]))
            if low == high:
                continue
            threshold = low + (high - low) / 2
            if threshold >= high:
                threshold = low
            ones = int(positives[i - 1])
            left = i - ones, ones
            right = int(totals[0]) - left[0], int(totals[1]) - left[1]
            weighted = (i * impurity(left, criterion) + (n - i) * impurity(right, criterion)) / n
            candidates.append(Split(axis, threshold, left, right, weighted, max(0., parent - weighted)))
    return candidates


def stratified_indices(labels, fraction, rng):
    training, validation = [], []
    for label in (0, 1):
        group = rng.permutation(np.flatnonzero(labels == label)).tolist()
        n_test = max(1, min(len(group) - 1, round(fraction * len(group)))) if len(group) > 1 else 0
        validation.extend(group[:n_test])
        training.extend(group[n_test:])
    return np.array(sorted(training), dtype=int), np.array(sorted(validation), dtype=int)


def predict(point, nodes):
    node = nodes["根"]
    while node.split is not None:
        split = node.split
        branch = "L" if point[split.axis] <= split.threshold else "R"
        node = nodes[node.id + branch]
    return node.prediction


def run(params, trace):
    data = matrix(params["points"], 100, 3, bound=100)
    if data.shape[1] != 3 or len(data) < 6 or not np.isin(data[:, 2], [0, 1]).all():
        raise InputError("请输入 6–100 行 x y label。坐标绝对值不超过 100，类别只能是 0 或 1。")
    points, labels = data[:, :2], data[:, 2].astype(int)
    train, validation = stratified_indices(labels, params["validation_fraction"], trace.rng)
    mins, maxs = points.min(axis=0), points.max(axis=0)
    margin = np.maximum((maxs - mins) * 0.1, 0.25)
    domain = (float(mins[0]-margin[0]), float(maxs[0]+margin[0]),
              float(mins[1]-margin[1]), float(maxs[1]+margin[1]))
    criterion = params["criterion"]
    tree = {}
    training_set = set(train)

    def make_node(identifier, depth, bounds, indices):
        counts = tuple(map(int, np.bincount(labels[indices], minlength=2)))
        node = Node(identifier, depth, bounds, counts, int(counts[1] > counts[0]), impurity(counts, criterion))
        tree[identifier] = node
        return node

    def metrics():
        predictions = np.array([predict(point, tree) for point in points])
        train_accuracy = float(np.mean(predictions[train] == labels[train]))
        validation_accuracy = float(np.mean(predictions[validation] == labels[validation]))
        return {"训练准确率": train_accuracy, "验证准确率": validation_accuracy,
                "准确率差距": train_accuracy - validation_accuracy,
                "训练样本数": len(train), "验证样本数": len(validation),
                "节点数": len(tree), "实际深度": max(node.depth for node in tree.values())}

    def state(current=None, candidates=(), selected=None):
        dots = [
            {"x": x, "y": y, "group": int(labels[i]), "shape": "circle" if i in training_set else "square",
             "label": f"{'训练' if i in training_set else '验证'}样本 {i + 1} · 类别 {labels[i]}"}
            for i, (x, y) in enumerate(points)
        ]
        regions = []
        nodes = []
        edges = []
        for node in tree.values():
            label = f"预测类别 {node.prediction}"
            if node.split is None:
                x0, x1, y0, y1 = node.bounds
                regions.append({"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0,
                                "group": node.prediction})
            else:
                label = f"{AXES[node.split.axis]} ≤ {node.split.threshold:.4g}"
                left, right = node.id + "L", node.id + "R"
                edges.extend([{"from": node.id, "to": left, "label": "是"},
                              {"from": node.id, "to": right, "label": "否"}])
            nodes.append({
                "id": node.id, "label": label,
                "detail": f"0:{node.counts[0]}  1:{node.counts[1]} · I={node.impurity:.3f}",
                "level": node.depth, "active": node is current,
            })
        charts = [
            view("scatter", "决策区域 · 圆形训练、方形验证", points=dots, regions=regions, domain=domain),
            view("tree", "树结构与节点类别分布", nodes=nodes, edges=edges),
        ]
        if candidates:
            rows = [[AXES[s.axis], s.threshold, *s.left, *s.right, s.weighted, s.gain] for s in candidates]
            charts.append(view("table", "候选切分点", columns=[
                "特征", "阈值", "左·类别 0", "左·类别 1", "右·类别 0", "右·类别 1", "加权不纯度", "增益",
            ], rows=rows, active=selected))
        return {"node": current.id if current else None, "node_counts": current.counts if current else None,
                "criterion": criterion, "views": charts}

    def grow(node, indices):
        trace.check()
        if node.impurity == 0 or node.depth >= params["max_depth"]:
            reason = "样本标签一致" if node.impurity == 0 else "达到最大深度"
            trace.emit("叶节点", f"{node.id}：{reason}，预测类别 {node.prediction}。", state(node), metrics())
            return
        candidates = candidate_splits(points[indices], labels[indices], params["min_leaf"], criterion)
        if not candidates:
            trace.emit("叶节点", f"{node.id} 没有满足最小叶节点限制的切分。", state(node), metrics())
            return
        selected = min(range(len(candidates)), key=lambda i: candidates[i].weighted)
        best = candidates[selected]
        trace.emit(
            "评估候选切分",
            f"{node.id} 共评估 {len(candidates)} 个阈值，表中标出加权不纯度最小的一项。",
            state(node, candidates, selected), metrics(),
        )
        node.split = best
        mask = points[indices, best.axis] <= best.threshold
        left_bounds, right_bounds = list(node.bounds), list(node.bounds)
        left_bounds[2 * best.axis + 1] = right_bounds[2 * best.axis] = best.threshold
        left = make_node(node.id + "L", node.depth + 1, tuple(left_bounds), indices[mask])
        right = make_node(node.id + "R", node.depth + 1, tuple(right_bounds), indices[~mask])
        trace.emit(
            "执行切分",
            f"{AXES[best.axis]} ≤ {best.threshold:.4g}，将当前节点拆为 {sum(best.left)} 和 {sum(best.right)} 个样本。"
            f"不纯度下降 {best.gain:.4g}。",
            state(node, candidates, selected), metrics(),
        )
        grow(left, indices[mask])
        grow(right, indices[~mask])

    root = make_node("根", 0, domain, train)
    trace.emit("划分训练与验证", "按类别和随机种子留出验证样本。切分只读取训练样本。", state(root), metrics())
    grow(root, train)
    final_metrics = metrics()
    trace.emit(
        "决策边界完成", "比较训练与留出验证准确率，观察最大深度改变后边界与泛化表现的变化。",
        state(), final_metrics, event_type="complete",
    )
    return {
        "metrics": final_metrics, "training_indices": train, "validation_indices": validation,
        "predictions": [predict(point, tree) for point in points],
        "nodes": {
            key: {"depth": node.depth, "counts": node.counts, "prediction": node.prediction,
                  "impurity": node.impurity, "split": (node.split.axis, node.split.threshold) if node.split else None}
            for key, node in tree.items()
        },
    }


EXHIBITS = [Exhibit(
    "decision-tree", "machine-learning", "决策树", "Decision Tree",
    "逐节点比较阈值和不纯度，同步观察决策边界、树结构与训练和验证误差。",
    "进阶", ["监督学习", "分类", "CART", "Gini", "Entropy"], [
        Param("points", "二分类样本", "points", DEFAULT_POINTS,
              "每行输入 x y label，标签只能为 0 或 1。可以通过散点编辑器添加和删除样本。"),
        Param("criterion", "切分指标", "select", "gini", "选取加权子节点不纯度最低的候选阈值。",
              options=CRITERIA),
        Param("max_depth", "最大深度", "integer", 3, "根节点深度为 0。增大允许更复杂的边界。", 0, 7, 1),
        Param("min_leaf", "最小叶节点样本数", "integer", 2, "每次切分后，两侧样本数均不得低于此值。", 1, 20, 1),
        Param("validation_fraction", "验证集比例", "number", 0.3, "按类别近似划分训练集与留出验证集。",
              0.15, 0.45, 0.01),
    ], run, {
        "含噪声的浅树": {"max_depth": 2, "min_leaf": 3},
        "含噪声的深树": {"max_depth": 7, "min_leaf": 1},
        "异或分布": {"points": XOR_POINTS, "max_depth": 4, "min_leaf": 1},
        "信息熵": {"criterion": "entropy"},
    }, "max_depth", "scatter",
)]
