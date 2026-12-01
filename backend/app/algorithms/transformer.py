"""小型 Pre-LN Decoder-only Transformer 和它的两条自回归执行路径。"""

from dataclasses import dataclass, field
from time import perf_counter

import numpy as np

from ..core import Exhibit, InputError, Param, numbers, softmax, view


@dataclass
class DenseOps:
    """只统计显式浮点矩阵乘法的 MAC，偏置和逐元素运算单列在知识区。"""
    macs: int = 0

    def multiply(self, left, right):
        rows, inner = left.shape
        self.macs += rows * inner * right.shape[1]
        return left @ right


def layer_norm(x, epsilon=1e-5):
    centered = x - x.mean(axis=-1, keepdims=True)
    return centered / np.sqrt(np.mean(centered**2, axis=-1, keepdims=True) + epsilon)


def positions(positions_of_input, dimension):
    features = np.arange(dimension)
    speed = 10_000.0 ** (-2 * (features // 2) / dimension)
    angle = np.asarray(positions_of_input)[:, None] * speed[None, :]
    return np.where(features % 2 == 0, np.sin(angle), np.cos(angle))


@dataclass
class Block:
    query: np.ndarray
    key: np.ndarray
    value: np.ndarray
    output: np.ndarray
    up: np.ndarray
    down: np.ndarray


@dataclass
class Decoder:
    embedding: np.ndarray
    blocks: list[Block]
    head: np.ndarray
    heads: int

    @property
    def dimension(self):
        return self.embedding.shape[1]


def make_decoder(rng, vocabulary, dimension, heads, layers):
    def weight(rows, cols):
        return rng.normal(0, 1 / np.sqrt(rows), (rows, cols))

    embedding = rng.normal(0, .35, (vocabulary, dimension))
    blocks = []
    for _ in range(layers):
        blocks.append(Block(
            *(weight(dimension, dimension) for _ in range(4)),
            weight(dimension, 2 * dimension), weight(2 * dimension, dimension),
        ))
    return Decoder(embedding, blocks, weight(dimension, vocabulary), heads)


def mat(title, matrix, **kwargs):
    return view("matrix", title, values=matrix, **kwargs)


def activation_stage(trace, label, description, tensors, visuals=None):
    if trace is None:
        return
    shapes = {name: " × ".join(map(str, tensor.shape)) for name, tensor in tensors.items()}
    trace.emit(label, description, {
        "shapes": shapes, **tensors,
        "views": [view("table", "张量形状", columns=["张量", "形状"], rows=list(shapes.items())),
                  *(visuals if visuals is not None else [mat(name, tensor) for name, tensor in tensors.items()])],
    }, {"当前张量数": len(shapes)}, event_type="module", caller_depth=2)


def forward(model, tokens, ops, previous=None, trace=None):
    """传入 previous 时只接收未缓存的新 Token，按缓存长度确定位置。"""
    offset = len(previous[0][0]) if previous else 0
    token_positions = np.arange(offset, offset + len(tokens))
    x_token = model.embedding[tokens]
    x_position = positions(token_positions, model.dimension)
    x = x_token + x_position
    activation_stage(trace, "输入与位置编码", "查表得到 Token Embedding，再加入对应绝对位置的 Sinusoidal Encoding。",
                     {"Token Embedding": x_token, "Position Encoding": x_position, "输入表示": x})
    outputs = []
    for index, layer in enumerate(model.blocks):
        if trace:
            trace.check()
        prefix = f"第 {index+1} 层"
        normalized = layer_norm(x)
        activation_stage(trace, prefix + " · LayerNorm", "按当前 Token 的特征归一化，仿射参数固定为 γ=1、β=0。",
                         {"残差输入": x, "归一化输入": normalized})
        query = ops.multiply(normalized, layer.query)
        new_key = ops.multiply(normalized, layer.key)
        new_value = ops.multiply(normalized, layer.value)
        if previous is None:
            key, value = new_key, new_value
        else:
            past_key, past_value = previous[index]
            key = np.concatenate((past_key, new_key))
            value = np.concatenate((past_value, new_value))
        outputs.append((key, value))

        width = model.dimension // model.heads
        mask = np.arange(len(key))[None, :] > token_positions[:, None]
        weights, heads_output = [], []
        for head in range(model.heads):
            chunk = slice(head * width, (head + 1) * width)
            dot = ops.multiply(query[:, chunk], key[:, chunk].T) / np.sqrt(width)
            weights.append(softmax(np.where(mask, -np.inf, dot)))
            heads_output.append(ops.multiply(weights[-1], value[:, chunk]))
        mixed = ops.multiply(np.concatenate(heads_output, axis=-1), layer.output)
        if trace:
            activation_stage(trace, prefix + " · 因果注意力", "分头计算缩放点积，屏蔽未来位置并按行归一化。",
                             {"Q": query, "K": key, "V": value, "Attention 输出": mixed},
                             [*[mat(f"Head {i+1} · 权重", w, scale="probability", selectable=True, masked=mask, rowLabel="Query", columnLabel="Key")
                                for i, w in enumerate(weights)], mat("Attention 输出", mixed)])
        after_attention = x + mixed
        activation_stage(trace, prefix + " · Attention 残差", "把注意力输出加回该层输入。",
                         {"Attention 输出": mixed, "残差结果": after_attention})
        activation = np.maximum(ops.multiply(layer_norm(after_attention), layer.up), 0)
        ffn = ops.multiply(activation, layer.down)
        x = after_attention + ffn
        activation_stage(trace, prefix + " · FFN 与残差", "先归一化，再进行升维、ReLU、降维，最后加回残差。",
                         {"ReLU 激活": activation, "FFN 输出": ffn, "带残差输出": x})
    hidden = layer_norm(x)
    logits = ops.multiply(hidden, model.head)
    return logits, hidden, outputs


def head_training(model, steps, learning_rate, trace):
    vocabulary = len(model.embedding)
    context = np.arange(5)
    expected = (context + 1) % vocabulary
    _, hidden, _ = forward(model, context, DenseOps())
    labels = np.eye(vocabulary)[expected]
    curve = []
    for step in range(steps + 1):
        trace.check()
        probs = softmax(hidden @ model.head)
        chosen = probs[np.arange(len(expected)), expected]
        loss = float(-np.log(np.maximum(chosen, 1e-300)).mean())
        curve.append([step, loss])
        if step == 0 or step == steps or step % 3 == 0:
            trace.emit("输出层训练", "固定 Embedding 和 Decoder 块。使用合成递增序列的真实交叉熵更新输出投影。",
                       {"input": context, "targets": expected, "target_probabilities": chosen,
                        "views": [view("line", "交叉熵 · 固定特征", series=[{"name": "训练 Loss", "points": curve}],
                                       xLabel="迭代", yLabel="Loss")]}, {"更新次数": step, "训练交叉熵": loss})
        if step < steps:
            model.head -= learning_rate * (hidden.T @ (probs - labels) / len(expected))
    return curve


def config(params, trace):
    tokens = numbers(params["tokens"], 16, integer=True, bound=31)
    if len(tokens) < 2 or min(tokens) < 0 or max(tokens) >= params["vocabulary"]:
        raise InputError(f"输入需要 2–16 个 Token ID，范围为 0–{params['vocabulary']-1}。")
    if params["dimension"] % params["heads"]:
        raise InputError("模型维度必须能被 Head 数整除。")
    return tokens, make_decoder(trace.rng, params["vocabulary"], params["dimension"], params["heads"], params["layers"])


def run_transformer(params, trace):
    tokens, model = config(params, trace)
    if params["train_steps"]:
        curve = head_training(model, params["train_steps"], params["rate"], trace)
        mode = "仅输出层经合成序列训练"
    else:
        curve = []
        mode = "固定种子随机初始化，未训练"
    ops = DenseOps()
    logits, hidden, _ = forward(model, tokens, ops, trace=trace)
    probs = softmax(logits)
    chosen = int(np.argmax(probs[-1]))
    metrics = {"模型权重": mode, "输入 Token": len(tokens), "层数": len(model.blocks),
               "矩阵乘法 MAC": ops.macs, "最大概率 Token": chosen, "最大概率": float(probs[-1, chosen])}
    trace.emit("Logits 与输出概率", f"{mode}。对每个位置的 Logits 进行 Softmax，最后一行是下一 Token 的分布。", {
        "hidden": hidden, "logits": logits, "probabilities": probs,
        "target_token": chosen, "views": [
            mat("输出 Logits", logits), mat("各位置的预测分布", probs, scale="probability"),
            view("bars", "最后位置的下一 Token 概率", values=probs[-1], active=[chosen],
                 labels=[str(i) for i in range(len(model.embedding))])],
    }, metrics, event_type="complete")
    return {"logits": logits, "probabilities": probs, "training": curve, "metrics": metrics}


@dataclass
class DecodePath:
    cached: bool
    ops: DenseOps = field(default_factory=DenseOps)
    cache: list | None = None
    compute_ms: float = 0

    def compute(self, model, context):
        inputs = context[-1:] if self.cache is not None else context
        start = perf_counter()
        logits, _, cache = forward(model, inputs, self.ops, self.cache)
        self.compute_ms += (perf_counter() - start) * 1000
        if self.cached:
            self.cache = cache
        return logits[-1]

    @property
    def bytes(self):
        return sum(x.nbytes for pair in self.cache or () for x in pair)


def run_cache(params, trace):
    prompt, model = config(params, trace)
    cached, baseline = DecodePath(True), DecodePath(False)
    context = prompt.copy()
    generated, measurements = [], []
    cache_logits, full_logits = [], []
    curves = [[], [], []]
    for index in range(params["generation"]):
        trace.check()
        without = baseline.compute(model, context)
        with_cache = cached.compute(model, context)
        full_logits.append(without)
        cache_logits.append(with_cache)
        delta = float(np.max(np.abs(without - with_cache)))
        token = int(np.argmax(without))
        cache_token = int(np.argmax(with_cache))
        generated.append(token)
        prob = softmax(with_cache)
        phase = "Prefill" if index == 0 else f"Decode · 第 {index} 个已生成 Token"
        cache_len = len(cached.cache[0][0])
        metrics = {"历史缓存 Token": cache_len, "无缓存 MAC（累积）": baseline.ops.macs,
                   "有缓存 MAC（累积）": cached.ops.macs, "K/V 张量字节": cached.bytes,
                   "Logits 最大绝对差": delta, "Greedy 一致": token == cache_token,
                   "无缓存计算 ms（累积）": baseline.compute_ms, "有缓存计算 ms（累积）": cached.compute_ms}
        measurements.append(metrics)
        curves[0].append([index, baseline.ops.macs])
        curves[1].append([index, cached.ops.macs])
        curves[2].append([index, cached.bytes])
        keys, values = cached.cache[0]
        trace.emit(phase, "首次为整个 Prompt 计算 K/V。" if index == 0 else
                   "有缓存路径只投影新 Token，再追加其 K/V；无缓存路径重新计算完整上下文。", {
            "input_ids": context, "baseline_logits": without, "cached_logits": with_cache,
            "no_cache_choice": token, "cache_choice": cache_token, "first_layer_k": keys, "first_layer_v": values,
            "views": [
                view("line", "两条路径 · 累积矩阵乘法 MAC", xLabel="生成步", yLabel="MAC",
                     series=[{"name": "无缓存", "points": curves[0]}, {"name": "有缓存", "points": curves[1]}]),
                view("line", "K/V 缓存占用", xLabel="生成步", yLabel="字节",
                     series=[{"name": "K/V 缓冲区", "points": curves[2]}]),
                view("flow", "自回归执行", items=[
                    {"label": "Prefill", "detail": f"{len(prompt)} 个 Prompt Token", "active": index == 0},
                    {"label": "KV Cache", "detail": f"复用 {cache_len-1 if index else 0} 个位置", "active": index>0},
                    {"label": "下一 Token", "detail": f"ID {token}", "active": True},
                ]),
                mat("第 1 层 · 缓存 K", keys), mat("第 1 层 · 缓存 V", values),
                view("bars", "下一 Token 概率", values=prob, active=[cache_token]),
            ],
        }, metrics, event_type="prefill" if index == 0 else "decode")
        context.append(token)
    metrics = {**measurements[-1],
               "全程 Logits 最大绝对差": max(row["Logits 最大绝对差"] for row in measurements),
               "全程 Greedy 一致": all(row["Greedy 一致"] for row in measurements)}
    trace.emit("双路径对比完成", "两条路径在相同上下文与权重上逐步比较；字节数只统计缓存 K/V 的 NumPy 缓冲区。",
               {**trace.events[-1]["state"], "generated": generated}, metrics, event_type="complete")
    return {"generated": generated, "baseline_logits": full_logits, "cached_logits": cache_logits,
            "operations": measurements, "metrics": metrics}


MODEL_PARAMS = [
    Param("tokens", "输入 Token ID", "text", "1 2 3 4", "空格或逗号分隔，支持 2–16 个合法 ID。"),
    Param("vocabulary", "词表大小", "integer", 12, "合成词表仅包含 0 到词表大小减一的 ID。", 6, 32, 1),
    Param("dimension", "模型维度", "integer", 8, "必须可被注意力头数整除。", 4, 24, 1),
    Param("heads", "注意力头数", "integer", 2, "每个头独立计算因果注意力。", 1, 4, 1),
    Param("layers", "Decoder 层数", "integer", 2, "每层使用独立权重。", 1, 3, 1),
]

EXHIBITS = [
    Exhibit("transformer", "llm", "Transformer 解码器", "Decoder-only Transformer",
            "逐层查看带因果遮罩的解码器，跟踪从 Token Embedding 到概率的张量变化。",
            "高级", ["Transformer", "Decoder-only", "LayerNorm", "FFN", "位置编码"], [
                *MODEL_PARAMS,
                Param("train_steps", "输出层训练步数", "integer", 0, "0 表示随机未训练。大于 0 时仅训练读出头。", 0, 30, 1),
                Param("rate", "输出层学习率", "number", .2, "仅在训练时使用，基础 Decoder 权重固定。", .01, 1, .01),
            ], run_transformer, {
                "单层单头": {"layers": 1, "heads": 1}, "合成后继预测": {"train_steps": 24},
                "多层多头": {"layers": 3, "dimension": 16, "heads": 4},
            }, "layers", "bars"),
    Exhibit("kv-cache", "llm", "KV Cache", "Key–Value Cache",
            "在相同权重和上下文下比较缓存与重算，观察 Prefill、Decode 和缓存体积。",
            "高级", ["KV Cache", "推理", "Prefill", "Decode", "Transformer"], [
                *MODEL_PARAMS,
                Param("generation", "生成 Token 数", "integer", 6, "第一步同时完成 Prefill 和第一项预测。", 2, 10, 1),
            ], run_cache, {
                "短 Prompt": {"tokens": "1 2", "generation": 4},
                "长 Prompt": {"tokens": "1 2 3 4 5 6 7 8 9 10 11 0 1 2 3 4", "generation": 10},
            }, "generation", "line"),
]
