"""用固定种子投影实现可检查的多头 Scaled Dot-Product Attention。"""

import numpy as np

from ..core import Exhibit, InputError, Param, matrix, softmax, view


def scaled_attention(query, key, value, causal):
    raw_scores = query @ key.T
    scaled_scores = raw_scores / np.sqrt(query.shape[-1])
    masked = np.triu(np.ones(scaled_scores.shape, dtype=bool), k=1) if causal else np.zeros_like(scaled_scores, dtype=bool)
    # 被遮挡的 logits 在指数运算后贡献为零。
    weights = softmax(np.where(masked, -np.inf, scaled_scores))
    return raw_scores, scaled_scores, masked, weights, weights @ value


def run(params, trace):
    dimension = params["dimension"]
    heads = params["heads"]
    if dimension % heads:
        raise InputError("Embedding Dimension 必须能被 Attention Head 整除。")
    supplied = params["vectors"].strip()
    if supplied:
        vectors = matrix(supplied, 8, 16, bound=10)
        if vectors.shape[1] != dimension or len(vectors) < 2:
            raise InputError(f"请输入 2–8 行、每行恰好 {dimension} 个数值。")
    else:
        vectors = trace.rng.normal(size=(params["tokens"], dimension))
    token_count = len(vectors)
    head_dimension = dimension // heads
    labels = [f"T{i + 1}" for i in range(token_count)]
    metrics = {"Token 数": token_count, "Embedding Dim": dimension, "Head 数": heads, "Head Dim": head_dimension}

    def tokens(title, array):
        return view("matrix", title, values=array, rows=labels, scale="diverging")

    def connections(title, array, **options):
        return view("matrix", title, values=array, rows=labels, columns=labels, **options)

    trace.emit("输入 Embedding", f"读取 {token_count} 个输入，每个向量有 {dimension} 维。", {
        "embedding": vectors, "views": [tokens("输入矩阵 X", vectors)],
    }, metrics)
    wq, wk, wv, wo = trace.rng.normal(scale=1 / np.sqrt(dimension), size=(4, dimension, dimension))
    q, k, v = vectors @ wq, vectors @ wk, vectors @ wv
    trace.emit("线性投影", "分别右乘 W_Q、W_K、W_V，得到 Query、Key 和 Value。", {
        "Q": q, "K": k, "V": v, "W_Q": wq, "W_K": wk, "W_V": wv,
        "views": [tokens("Query · Q", q), tokens("Key · K", k), tokens("Value · V", v)],
    }, metrics)

    head_outputs = []
    attention_matrices = []
    for index in range(heads):
        head = index + 1
        start = index * head_dimension
        columns = slice(start, start + head_dimension)
        query, key, value = q[:, columns], k[:, columns], v[:, columns]
        raw, scaled, mask, weights, output = scaled_attention(query, key, value, params["causal"])
        head_metrics = {**metrics, "当前 Head": head}
        trace.emit("分头与点积", f"第 {head} 个 Head 取第 {start + 1}–{start + head_dimension} 列，计算 QKᵀ。", {
            "head": head, "Q_head": query, "K_head": key, "V_head": value, "scores": raw,
            "views": [connections(f"Head {head} · QKᵀ", raw, scale="diverging"), tokens(f"Head {head} · Q", query)],
        }, head_metrics)

        # 轨迹编码使用空值表示 -∞，保证合法 JSON。
        masked_scores = np.where(mask, None, scaled).tolist()
        trace.emit("缩放与 Mask", f"以 √{head_dimension} 缩放分数。Causal Mask {'遮挡未来位置' if params['causal'] else '已关闭'}。", {
            "head": head, "scaled_scores": scaled, "masked_scores": masked_scores, "mask": mask,
            "views": [connections(f"Head {head} · 缩放后", scaled, scale="diverging"),
                      connections(f"Head {head} · 应用 Mask", masked_scores, scale="diverging")],
        }, {**head_metrics, "被遮挡位置": int(mask.sum())})

        weight_view = connections(f"Head {head} · 注意力权重", weights, scale="probability", selectable=True, masked=mask, rowLabel="Query", columnLabel="Key")
        trace.emit("逐行 Softmax", "将每个 Query 对各 Key 的分数归一化为概率分布。选择一行可检查对应 Token。", {
            "head": head, "weights": weights, "row_sums": weights.sum(axis=1), "views": [weight_view],
        }, {**head_metrics, "归一化行数": token_count}, event_type="attention_weights")
        trace.emit("加权求和", "将注意力权重与 Value 相乘，得到该 Head 在每个位置的输出向量。", {
            "head": head, "weights": weights, "output": output,
            "views": [weight_view, tokens(f"Head {head} · 加权 Value", output)],
        }, head_metrics)
        attention_matrices.append(weights)
        head_outputs.append(output)

    joined = np.concatenate(head_outputs, axis=1)
    result = joined @ wo
    error = max(float(np.max(np.abs(weights.sum(axis=1) - 1))) for weights in attention_matrices)
    metrics.update({"归一化最大误差": error, "输出形状": f"{token_count} × {dimension}"})
    trace.emit("拼接与输出投影", "沿特征维拼接各 Head，再右乘 W_O 得到最终表示。", {
        "concatenated": joined, "W_O": wo, "output": result,
        "views": [tokens("多头注意力输出", result), *[
            connections(f"Head {i + 1} · 注意力权重", weights, scale="probability", selectable=True, masked=mask, rowLabel="Query", columnLabel="Key")
            for i, weights in enumerate(attention_matrices)
        ]],
    }, metrics, event_type="complete")
    return {
        "embedding": vectors, "Q": q, "K": k, "V": v, "W_O": wo,
        "weights": attention_matrices, "head_outputs": head_outputs, "output": result, "metrics": metrics,
    }


EXHIBITS = [Exhibit(
    "self-attention", "llm", "自注意力", "Self-Attention",
    "拆解 Query、Key、Value、因果遮罩和多头计算，检查每个 Token 从哪些位置汇聚信息。",
    "进阶", ["Attention", "Softmax", "Mask", "Transformer", "自注意力", "多头"], [
        Param("tokens", "Token 数", "integer", 5, "留空输入矩阵时，用种子生成这些向量。", 2, 8, 1),
        Param("dimension", "Embedding Dimension", "integer", 8, "每个向量的特征数，必须能被 Head 数整除。", 2, 16, 1),
        Param("heads", "Attention Head", "integer", 2, "沿特征维等分，每个头独立计算。", 1, 4, 1),
        Param("causal", "Causal Mask", "boolean", True, "开启后位置 i 仅能访问位置 j ≤ i。"),
        Param("vectors", "自定义 Embedding", "textarea", "", "每行一个向量，数值用空格或逗号分隔。留空使用种子生成。"),
    ], run, {
        "双向注意力": {"causal": False, "heads": 2},
        "单头因果": {"causal": True, "heads": 1},
        "多头因果": {"causal": True, "heads": 4, "dimension": 8},
        "手算矩阵": {"dimension": 2, "heads": 1, "vectors": "1 0\n0 1\n1 1"},
    }, "causal", "matrix",
)]
