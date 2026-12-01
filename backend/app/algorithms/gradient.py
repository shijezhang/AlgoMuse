"""对解析目标函数运行梯度下降、Heavy-ball Momentum 和 Adam。"""

import numpy as np

from ..core import Exhibit, Param, view


METHODS = {"gd": "普通梯度下降", "momentum": "Momentum", "adam": "Adam"}
OBJECTIVES = {
    "parabola": "一元 · 抛物线",
    "double-well": "一元 · 双阱",
    "bowl": "二元 · 圆形损失面",
    "valley": "二元 · 狭长损失面",
}


def objective(name, position):
    x = position[0]
    if name == "parabola":
        return x**2 / 2, np.array([x])
    if name == "double-well":
        return (x**2 - 1)**2 / 4, np.array([x * (x**2 - 1)])
    y = position[1]
    curvature = 1 if name == "bowl" else 12
    return (x**2 + curvature * y**2) / 2, np.array([x, curvature * y])


def plots(name, positions, losses):
    title = "损失随迭代变化"
    history = view("line", title, series=[{"name": "Loss", "points": list(enumerate(losses))}], xLabel="迭代", yLabel="Loss")
    radius = max(3, float(np.max(np.abs(positions)))) * 1.05
    if len(positions[0]) == 1:
        xs = np.linspace(-radius, radius, 73)
        curve = [(float(x), objective(name, [x])[0]) for x in xs]
        trajectory = list(zip((p[0] for p in positions), losses))
        return [
            view("line", "目标函数与参数轨迹", series=[
                {"name": "目标函数", "points": curve},
                {"name": "优化轨迹", "points": trajectory},
            ], xLabel="x", yLabel="f(x)"),
            history,
        ]
    curvature = 1 if name == "bowl" else 12
    angles = np.linspace(0, 2 * np.pi, 57)
    # 椭圆满足 x² + curvature·y² = r²，所以每条线上的目标函数恒定。
    contours = [
        {"path": np.column_stack((r * np.cos(angles), r * np.sin(angles) / np.sqrt(curvature)))}
        for r in (0.5, 1.0, 2.0, 3.0, 5.0)
    ]
    return [
        view("line", "损失等高线与二维轨迹", series=[{
            "name": "优化轨迹", "points": positions,
        }], contours=contours, xLabel="x", yLabel="y"),
        history,
    ]


def run(params, trace):
    method = params["method"]
    name = params["objective"]
    point = np.array([params["x"]] if name in {"parabola", "double-well"} else [params["x"], params["y"]])
    point = point.astype(float)
    rate = params["rate"]
    momentum = params["momentum"]
    beta1 = params["beta1"]
    beta2 = params["beta2"]
    moment = np.zeros_like(point)
    square_moment = np.zeros_like(point)
    previous_delta = np.zeros_like(point)
    positions = []
    losses = []
    status = "达到迭代上限"
    largest_delta = 0.0
    for step in range(params["iterations"] + 1):
        loss, gradient = objective(name, point)
        norm = float(np.linalg.norm(gradient))
        positions.append(point.tolist())
        losses.append(float(loss))
        metrics = {"Loss": loss, "梯度范数": norm, "迭代次数": step, "最大更新范数": largest_delta}
        state = {
            "position": point, "gradient": gradient, "update": previous_delta,
            "first_moment_or_velocity": moment, "second_moment": square_moment,
            "views": plots(name, positions, losses),
        }
        if abs(loss) >= 1e10:
            status = "发散阈值"
        elif norm <= 1e-6:
            status = "梯度接近零"
        if status != "达到迭代上限" or step == params["iterations"]:
            trace.emit(status, f"停止点 Loss = {loss:.6g}，梯度范数 = {norm:.6g}。", state, metrics, event_type="complete")
            break
        if step == 0:
            trace.emit("初始位置", "计算初始损失和解析梯度。", state, metrics)
        else:
            trace.emit("参数更新", f"使用 {METHODS[method]} 到达当前位置，重新求梯度。", state, metrics)

        if method == "gd":
            delta = -rate * gradient
        elif method == "momentum":
            moment = momentum * moment + gradient
            delta = -rate * moment
        else:
            moment = beta1 * moment + (1 - beta1) * gradient
            square_moment = beta2 * square_moment + (1 - beta2) * gradient**2
            t = step + 1
            corrected_mean = moment / (1 - beta1**t)
            corrected_square = square_moment / (1 - beta2**t)
            delta = -rate * corrected_mean / (np.sqrt(corrected_square) + 1e-8)
        previous_delta = delta
        largest_delta = max(largest_delta, float(np.linalg.norm(delta)))
        point = point + delta

    return {
        "position": point, "losses": losses, "trajectory": positions, "status": status,
        "metrics": {**metrics, "初始 Loss": losses[0], "结束条件": status},
    }


EXHIBITS = [Exhibit(
    "gradient-descent", "machine-learning", "梯度下降", "Gradient Descent",
    "沿着真实损失面追踪参数更新，理解学习率、Momentum 与 Adam 如何改变优化轨迹。",
    "入门", ["优化", "梯度", "Adam", "Momentum"], [
        Param("method", "优化器", "select", "gd", "在相同目标和初始位置上运行不同更新规则。", options=METHODS),
        Param("objective", "目标函数", "select", "valley", "一元函数直接画曲线，二元函数绘制精确等高线。", options=OBJECTIVES),
        Param("rate", "学习率", "number", 0.09, "控制每次参数更新的幅度。", 0.001, 2, 0.001),
        Param("x", "初始 x", "number", -2.8, "一元、二元目标都使用此坐标。", -5, 5, 0.1),
        Param("y", "初始 y", "number", 1.8, "只对二元目标生效。", -5, 5, 0.1),
        Param("iterations", "迭代次数", "integer", 35, "梯度过小或损失超过发散阈值时提前结束。", 1, 100, 1),
        Param("momentum", "Momentum 系数", "number", 0.75, "Heavy-ball 速度的历史保留比例。", 0, 0.99, 0.01),
        Param("beta1", "Adam β₁", "number", 0.9, "梯度一阶矩的衰减系数。", 0, 0.99, 0.01),
        Param("beta2", "Adam β₂", "number", 0.999, "梯度平方二阶矩的衰减系数。", 0, 0.9999, 0.0001),
    ], run, {
        "稳定下降": {"objective": "valley", "method": "gd", "rate": 0.07},
        "震荡下降": {"objective": "valley", "method": "gd", "rate": 0.16},
        "学习率过高": {"objective": "valley", "method": "gd", "rate": 0.28},
        "双阱中的 Adam": {"objective": "double-well", "method": "adam", "x": 0.3, "rate": 0.06},
    }, "method", "line",
)]
