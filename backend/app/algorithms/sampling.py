"""Single-position sampling from editable synthetic logits."""

from collections import Counter

import numpy as np

from ..core import Exhibit, InputError, Param, numbers, softmax, view

STRATEGIES = {"greedy": "Greedy", "temperature": "Temperature", "top_k": "Top-K", "top_p": "Top-P"}


def distribution(logits, method, temperature, k, p):
    raw = softmax(logits)
    scaled = raw if method == "greedy" else softmax(logits / temperature)
    order = np.argsort(-scaled, kind="stable")
    if method == "greedy":
        selected = order[:1]
    elif method == "top_k":
        selected = order[:k]
    elif method == "top_p":
        last = np.searchsorted(np.cumsum(scaled[order]), p, side="left")
        selected = order if p == 1 else order[:last + 1]
    else:
        selected = order
    probabilities = np.zeros_like(scaled)
    probabilities[selected] = scaled[selected] / scaled[selected].sum()
    return raw, scaled, selected, probabilities


def run(params, trace):
    logits = np.array(numbers(params["logits"], 24, bound=50))
    labels = params["tokens"].split() or [f"T{i}" for i in range(len(logits))]
    if len(labels) != len(logits) or len(set(labels)) != len(labels) or any(len(token) > 12 for token in labels):
        raise InputError("Token 名称必须互异、每项最多 12 个字符，并且与 Logits 数量相同；留空使用编号。")
    method, count = params["method"], params["samples"]
    raw, scaled, selected, probabilities = distribution(logits, method, params["temperature"], params["top_k"], params["top_p"])

    def bars(title, values, **style):
        return view("bars", title, values=values, labels=labels, **style)

    trace.emit("Logits 与 Softmax", "读取用户编辑的合成 Logits，减去最大值后计算 Softmax。", {
        "logits": logits, "raw_probabilities": raw,
        "views": [bars("原始 Softmax", raw), bars("合成 Logits", logits)],
    }, {"Token 数": len(labels)})
    trace.emit("候选筛选", {
        "greedy": "仅保留概率最大的 Token；并列时按输入顺序。",
        "temperature": "缩放后保留全部 Token。",
        "top_k": "保留缩放后概率最大的 K 项，K 大于词表时保留全部。",
        "top_p": "按概率降序累加，保留达到 P 的最短前缀，包含越过阈值的 Token。",
    }[method], {"scaled_probabilities": scaled, "candidates": selected, "views": [
        bars("筛选前概率 · 高亮保留项", scaled, active=selected.tolist()),
        view("table", "候选累计概率", columns=["Token", "候选概率", "累计概率"], rows=list(zip(
            [labels[i] for i in selected], scaled[selected], np.cumsum(scaled[selected]),
        ))),
    ]}, {"候选个数": len(selected), "保留概率质量": scaled[selected].sum()}, event_type="filter")

    cdf = np.cumsum(probabilities[selected])
    cdf[-1] = 1
    if method == "greedy":
        uniforms = None
        samples = np.full(count, selected[0])
    else:
        uniforms = trace.rng.random(count)
        samples = selected[np.searchsorted(cdf, uniforms, side="right")]
    first = int(samples[0])
    pick = np.flatnonzero(selected == first)[0]
    interval = [0 if pick == 0 else cdf[pick-1], cdf[pick]]
    trace.emit("重新归一化与抽样", (
        "Greedy 直接输出最大项，无需随机数。" if uniforms is None else
        f"第一个均匀随机数 {uniforms[0]:.5f} 落入 {labels[first]} 的累积概率区间。"
    ), {"first_index": first, "first_uniform": None if uniforms is None else uniforms[0],
        "interval": interval, "probabilities": probabilities, "views": [
            bars("归一化概率 · 首次抽样", probabilities, active=[first]),
            view("tokens", "前 20 次抽样", items=[{"text": labels[i], "id": int(i)} for i in samples[:20]]),
        ]}, {"概率总和": probabilities.sum(), "首次结果": labels[first]}, event_type="sample")

    counts = Counter(samples)
    frequencies = np.array([counts[i]/count for i in range(len(labels))])
    metrics = {"采样次数": count, "候选个数": len(selected), "首次结果": labels[first],
               "总变差距离": np.abs(frequencies-probabilities).sum()/2}
    trace.emit("经验频率与理论概率", "比较同一分布重复抽样的频率和理论值。总变差距离是各项绝对误差之和的一半。", {
        "views": [bars("理论概率", probabilities), bars("实际采样频率", frequencies),
                  view("table", "概率和频率明细", columns=["Token", "理论概率", "实际频率", "次数"],
                       rows=list(zip(labels, probabilities, frequencies, [counts[i] for i in range(len(labels))])))],
    }, metrics, event_type="complete")
    return {"tokens": labels, "logits": logits, "candidates": selected, "probabilities": probabilities,
            "frequencies": frequencies, "samples": samples, "metrics": metrics}


EXHIBITS = [Exhibit(
    "llm-sampling", "llm", "LLM 推理采样", "LLM Sampling",
    "使用可编辑的合成 Logits，比较 Greedy、Temperature、Top-K 和 Top-P。", "基础",
    ["解码", "Temperature", "Top-K", "Top-P", "Softmax", "Nucleus"],
    [
        Param("logits", "合成 Logits", "textarea", "3 2.7 2 1.5 0.1 -1", "1–24 个值，范围 −50 至 50。"),
        Param("tokens", "Token 名称", "text", "", "使用空格分隔。留空自动生成 T0、T1 等。"),
        Param("method", "解码策略", "select", "top_p", "先缩放，再按所选策略筛选。", options=STRATEGIES),
        Param("temperature", "Temperature", "number", 1.0, "Greedy 忽略温度；其他策略先将 Logits 除以该值。", .05, 5, .05),
        Param("top_k", "Top-K", "integer", 3, "仅对 Top-K 生效，保留的候选数量。", 1, 24),
        Param("top_p", "Top-P", "number", .75, "仅对 Top-P 生效，累计概率阈值。", .01, 1, .01),
        Param("samples", "重复采样次数", "integer", 1000, "固定种子时使用相同的均匀随机数序列。", 1, 10000),
    ], run, {"Greedy": {"method": "greedy"}, "更高温度": {"method": "temperature", "temperature": 2},
             "Top-K": {"method": "top_k"}},
    compare_key="top_p", compare_options=('method', 'temperature', 'top_k'), preview="bars",
)]
