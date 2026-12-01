"""Load exhibit modules from the trusted application package."""

from collections.abc import Mapping
from importlib import import_module
from pkgutil import iter_modules
from types import MappingProxyType

from . import algorithms
from .core import Exhibit

_GALLERIES = [
    dict(id="classical", title="经典算法", english="Algorithms & Data Structures", accent="purple", icon="boxes",
         description="从排序、路径探索到状态转移，建立计算机科学的基本直觉。",
         roadmap=["sorting", "graph-search", "dynamic-programming"]),
    dict(id="machine-learning", title="机器学习", english="Machine Learning", accent="green", icon="chart",
         description="从目标函数、数据分布和模型边界理解机器学习。",
         roadmap=["gradient-descent", "k-means", "decision-tree", "pca"]),
    dict(id="deep-learning", title="深度学习", english="Deep Learning", accent="blue", icon="network",
         description="沿着张量的流动理解神经网络、卷积和时间序列。",
         roadmap=["mlp", "cnn", "rnn"]),
    dict(id="llm", title="大语言模型", english="Large Language Models", accent="pink", icon="layers",
         description="从文本分词到生成缓存，拆解语言模型的核心组件。",
         roadmap=["bpe", "self-attention", "transformer", "kv-cache"]),
    dict(id="post-training", title="模型后训练", english="Post-Training & RL", accent="amber", icon="sliders",
         description="通过轻量化策略、偏好和奖励实验研究模型后训练。",
         roadmap=["sft", "ppo", "dpo", "grpo"]),
    dict(id="agent", title="AI Agent", english="Agentic Systems", accent="cyan", icon="workflow",
         description="观察检索、工具调用、规划与记忆如何组成执行系统。",
         roadmap=["rag", "agent-loop"]),
]


def _load_exhibits() -> Mapping[str, Exhibit]:
    gallery_ids = {gallery["id"] for gallery in _GALLERIES}
    registry = {}
    for _, module_name, _ in iter_modules(algorithms.__path__):
        if module_name.startswith("_"):
            continue
        module = import_module(f"{algorithms.__name__}.{module_name}")
        for exhibit in module.EXHIBITS:
            if exhibit.id in registry:
                raise RuntimeError(f"Duplicate exhibit ID: {exhibit.id}")
            if exhibit.gallery not in gallery_ids:
                raise RuntimeError(f"Unknown gallery: {exhibit.gallery}")
            registry[exhibit.id] = exhibit
    return MappingProxyType(registry)


REGISTRY = _load_exhibits()


def catalog() -> dict:
    galleries = []
    exhibits = []
    for gallery in _GALLERIES:
        galleries.append(dict(gallery, roadmap=list(gallery["roadmap"])))
        members = [exhibit for exhibit in REGISTRY.values() if exhibit.gallery == gallery["id"]]
        order = {identifier: index for index, identifier in enumerate(gallery["roadmap"])}
        exhibits.extend(e.metadata() for e in sorted(members, key=lambda e: (order.get(e.id, len(order)), e.id)))
    return {"galleries": galleries, "exhibits": exhibits}
