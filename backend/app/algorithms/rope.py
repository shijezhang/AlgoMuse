"""Rotary position encoding on contiguous pairs of Q and K components."""

import numpy as np

from ..core import Exhibit, InputError, Param, numbers, view


def rotate(vector, angles):
    pairs = vector.reshape(-1, 2)
    a, b = pairs.T
    c, s = np.cos(angles), np.sin(angles)
    return np.column_stack((a*c - b*s, a*s + b*c)).ravel()


def run(params, trace):
    dim, base, m, n = (params[key] for key in ("dimension", "base", "query_position", "key_position"))
    if dim % 2:
        raise InputError("Embedding Dimension 需要为偶数。")
    frequencies = base ** (-2 * np.arange(dim//2) / dim)
    q = np.array(numbers(params["query"], 32)) if params["query"].strip() else np.resize([1., .4, -.6, .8], dim)
    k = np.array(numbers(params["key"], 32)) if params["key"].strip() else np.resize([.3, .9, .7, -.4], dim)
    if q.size != dim or k.size != dim:
        raise InputError("Q、K 的数值个数必须等于 Embedding Dimension；可留空使用示例。")
    pair = params["pair_index"]
    if pair >= dim//2:
        raise InputError(f"当前向量只有 {dim//2} 对分量，旋转观察对从 0 开始编号。")
    j = 2*pair
    extent = max(1, np.linalg.norm(q[j:j+2]), np.linalg.norm(k[j:j+2])) * 1.15
    frequency_rows = list(zip(range(dim//2), frequencies, m * frequencies, n * frequencies))

    def rotation_view(qt, kt, progress):
        vectors = []
        points = [{"x": 0, "y": 0, "label": "原点"}]
        for group, (label, original, rotated, pos) in enumerate([("Q", q, qt, m), ("K", k, kt, n)]):
            start, end = original[j:j+2], rotated[j:j+2]
            angle = pos * frequencies[pair] * progress
            # Keep visible the last revolution when positions span many full turns.
            arc_angles = np.linspace(max(0, angle-2*np.pi), angle, 60)
            arc = [rotate(start, np.array([a])) for a in arc_angles]
            vectors.extend([
                {"name": label + " 原向量", "group": group, "dash": True, "points": [[0, 0], start]},
                {"name": label + " 旋转轨迹", "group": group, "dash": True, "points": arc},
                {"name": label + " 旋转向量", "group": group, "points": [[0, 0], end]},
            ])
            points.append({"x": end[0], "y": end[1], "group": group, "label": f"{label} ({end[0]:.4g}, {end[1]:.4g})"})
        return view("scatter", f"第 {pair} 对向量旋转", points=points, lines=vectors, equalAspect=True,
                    domain=[-extent, extent, -extent, extent], legend=True)

    frequency_table = view("table", "频率及最终旋转角", columns=["分量对", "频率 rad/位置", "Q 角度 rad", "K 角度 rad"], rows=frequency_rows)
    for frame in range(13):
        progress = frame / 12
        qt, kt = rotate(q, progress*m*frequencies), rotate(k, progress*n*frequencies)
        trace.emit("二维旋转", f"Q 与 K 分别走到各自角度的 {progress:.0%}。虚线表示原向量和最近一圈内的旋转弧。",
                   {"q": qt, "k": kt, "progress": progress, "views": [
                       rotation_view(qt, kt, progress), frequency_table,
                       view("matrix", "旋转前后分量", values=[q, qt, k, kt], rows=["Q 原始", "Q 当前", "K 原始", "K 当前"]),
                   ]}, {"旋转进度": progress, "当前点积": qt @ kt},
                   event_type="rotation" if frame in {0, 12} else "state")

    span = min(64, max(12, abs(n - m) + 6))

    def position_vector(pos):
        angles = pos * frequencies
        return np.column_stack((np.sin(angles), np.cos(angles))).ravel()

    def absolute_score(a, b):
        # Add sinusoidal position vectors with identity Q/K projections for this comparison.
        return (q + position_vector(a)) @ (k + position_vector(b))

    deltas = sorted(set(range(-span, span+1)) | {n-m})
    curve = [[delta, q @ rotate(k, delta * frequencies)] for delta in deltas]
    shifted_dot = rotate(q, (m+5)*frequencies) @ rotate(k, (n+5)*frequencies)
    relative_dot = q @ rotate(k, (n-m)*frequencies)
    metrics = {"原始点积": q @ k, "RoPE 点积": qt @ kt, "相对位置 K−Q": n-m,
               "共同平移 5 后的点积误差": abs(shifted_dot - qt @ kt)}
    trace.emit("相对位置与绝对编码", "固定原始 Q、K，对比相对位置曲线。移动两者相同距离，旋转点积保持不变；加法编码可能变化。", {
        "views": [
            view("line", "相对位置与 RoPE 点积", series=[{"name": "相对位置曲线", "points": curve}, {"name": "当前位置", "points": [[n-m, relative_dot]]}],
                 xLabel="K 位置 − Q 位置", yLabel="点积"),
            view("table", "共同平移对比", columns=["位置", "RoPE 点积", "绝对正弦编码加法后点积"], rows=[
                [f"Q={m}, K={n}", qt @ kt, absolute_score(m, n)],
                [f"Q={m+5}, K={n+5}", shifted_dot, absolute_score(m+5, n+5)],
            ]),
            rotation_view(qt, kt, 1), frequency_table,
        ],
    }, metrics, event_type="complete")
    return {"q": q, "k": k, "rotated_q": qt, "rotated_k": kt, "frequencies": frequencies,
            "relative_dot": relative_dot, "shifted_dot": shifted_dot, "metrics": metrics}


EXHIBITS = [Exhibit(
    "rope", "llm", "RoPE 旋转位置编码", "Rotary Position Embedding",
    "在二维平面中观察 Q 与 K 的旋转，验证点积如何编码相对位置。", "进阶",
    ["Token Position", "RoFormer", "Attention", "相对位置"],
    [
        Param("query_position", "Q Token Position", "integer", 1, "查询 Token 的绝对位置。", 0, 256),
        Param("key_position", "K Token Position", "integer", 4, "键 Token 的绝对位置。", 0, 256),
        Param("dimension", "Embedding Dimension", "integer", 8, "偶数，连续的两个分量组成一个旋转对。", 2, 32, 2),
        Param("base", "Frequency Base", "number", 10000, "第 j 对分量的频率为 Base^(-2j/d)。", 2, 1_000_000),
        Param("pair_index", "观察分量对", "integer", 0, "从 0 开始，包括从最低索引到最高索引的分量对。", 0, 15),
        Param("query", "Q 向量", "text", "", "留空使用示例；否则输入与维度相同的数值。"),
        Param("key", "K 向量", "text", "", "留空使用示例；否则输入与维度相同的数值。"),
    ], run, {"慢频分量": {"pair_index": 1}, "相同位置": {"key_position": 1}},
    compare_key="key_position", preview="scatter",
)]
