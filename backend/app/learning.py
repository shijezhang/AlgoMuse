"""Curated exhibit IDs for related reading and ordered learning paths."""

PREREQUISITES = {
    "dynamic-programming": ["graph-search"],
    "k-means": ["gradient-descent"],
    "decision-tree": ["sorting"],
    "pca": ["gradient-descent"],
    "svm": ["gradient-descent"],
    "mlp": ["gradient-descent"],
    "cnn": ["mlp"],
    "rnn": ["mlp"],
    "normalization": ["mlp"],
    "self-attention": ["mlp"],
    "transformer": ["bpe", "self-attention", "normalization"],
    "rope": ["self-attention", "transformer"],
    "kv-cache": ["transformer"],
    "llm-sampling": ["bpe", "transformer"],
    "sft": ["mlp", "transformer"],
    "q-learning": ["graph-search", "dynamic-programming"],
    "ppo": ["q-learning", "gradient-descent"],
    "dpo": ["sft"],
    "grpo": ["ppo"],
    "rag": ["bpe"],
    "agent-memory": ["rag"],
    "agent-loop": ["graph-search", "rag", "agent-memory"],
}

# Comparison and application associations can be explored from either end.
COMPARISONS = [
    ("graph-search", "dynamic-programming"), ("decision-tree", "svm"), ("pca", "normalization"),
    ("mlp", "cnn"), ("cnn", "rnn"), ("rnn", "self-attention"), ("ppo", "dpo"),
    ("dpo", "grpo"), ("sft", "dpo"), ("q-learning", "ppo"), ("rag", "agent-memory"),
]
APPLICATIONS = [
    ("sorting", "llm-sampling"), ("sorting", "rag"), ("k-means", "rag"), ("cnn", "normalization"),
    ("rope", "kv-cache"), ("kv-cache", "llm-sampling"), ("sft", "ppo"), ("rag", "agent-loop"),
    ("llm-sampling", "grpo"), ("llm-sampling", "agent-loop"), ("agent-memory", "agent-loop"),
]

LEARNING_PATHS = [
    dict(id="foundations", title="经典算法与机器学习基础",
         description="从基本的数据操作和搜索学到目标函数、分类、聚类与降维。",
         steps=["sorting", "graph-search", "dynamic-programming", "gradient-descent",
                "k-means", "decision-tree", "svm", "pca"]),
    dict(id="deep-learning", title="深度学习与神经网络",
         description="从一次梯度更新出发，学习反向传播、空间与序列建模、归一化。",
         steps=["gradient-descent", "mlp", "cnn", "rnn", "normalization", "self-attention"]),
    dict(id="language-models", title="大语言模型原理与后训练",
         description="沿 Token 的输入、预测、解码和训练目标拆解语言模型。",
         steps=["bpe", "self-attention", "transformer", "rope", "kv-cache", "llm-sampling",
                "sft", "q-learning", "ppo", "dpo", "grpo"]),
    dict(id="agent-systems", title="AI Agent 与智能体系统",
         description="从路径搜索和候选排序进入检索、记忆与工具执行。",
         steps=["graph-search", "llm-sampling", "rag", "agent-memory", "agent-loop"]),
]


def neighbors(exhibit_id, pairs):
    return [b if a == exhibit_id else a for a, b in pairs if exhibit_id in (a, b)]


def relationships(exhibit_id):
    return {
        "prerequisites": PREREQUISITES.get(exhibit_id, []),
        "next_steps": [target for target, prerequisites in PREREQUISITES.items() if exhibit_id in prerequisites],
        "comparisons": neighbors(exhibit_id, COMPARISONS),
        "applications": neighbors(exhibit_id, APPLICATIONS),
    }
