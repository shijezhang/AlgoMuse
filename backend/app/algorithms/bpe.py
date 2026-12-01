"""Unicode 字符级 BPE。训练与编码共享同一条非重叠合并规则。"""

import re
from collections import Counter

from ..core import Exhibit, InputError, Param, view


def pretokenize(text):
    # 空白、词和标点分别构成预分词边界，保留原始字符。
    return [tuple(piece) for piece in re.findall(r"\s+|\w+|[^\w\s]", text)]


def merge_pair(symbols, pair):
    output = []
    cursor = 0
    while cursor < len(symbols):
        if symbols[cursor:cursor + 2] == pair:
            output.append("".join(pair))
            cursor += 2
        else:
            output.append(symbols[cursor])
            cursor += 1
    return tuple(output)


def pair_counts(corpus):
    pairs = Counter()
    for symbols, count in corpus.items():
        for pair in zip(symbols, symbols[1:]):
            pairs[pair] += count
    return pairs


def encode(text, merges, vocabulary, on_merge=None):
    pieces = pretokenize(text)
    for pair in merges:
        merged = [merge_pair(piece, pair) for piece in pieces]
        if on_merge and merged != pieces:
            on_merge(pair, merged)
        pieces = merged
    return [(token, vocabulary.get(token, 0)) for piece in pieces for token in piece]


def visible(symbol):
    return symbol.replace(" ", "␠").replace("\n", "↵").replace("\t", "⇥").replace("\r", "␍")


def token_view(title, pairs):
    return view("tokens", title, items=[{"text": visible(s), "id": i} for s, i in pairs])


def run(params, trace):
    corpus_text = params["corpus"]
    text = params["text"]
    if not corpus_text.strip() or not text or len(corpus_text) > 1_600 or len(text) > 160:
        raise InputError("训练语料需要 1–1,600 个字符并至少含一个非空白字符，编码文本需要 1–160 个字符。")
    corpus = Counter(pretokenize(corpus_text))
    alphabet = sorted({symbol for piece in corpus for symbol in piece})
    vocabulary = {token: i for i, token in enumerate(alphabet, 1)}
    if len(vocabulary) + 1 > params["target"]:
        raise InputError(f"字符表加上 UNK 已有 {len(vocabulary)+1} 项，目标词表需要至少这么大。")
    merges = []
    trace.emit("初始词表", "以 Unicode 字符为初始符号，保留预分词边界，ID 0 用于未知字符。", {
        "vocabulary": vocabulary, "pretokenized": ["".join(p) for p in pretokenize(corpus_text)][:60],
        "views": [token_view("初始字符 · Token ID", [("<UNK>", 0), *vocabulary.items()])],
    }, {"词表大小": len(vocabulary) + 1, "预分词数": sum(corpus.values())})
    while len(vocabulary) + 1 < params["target"]:
        trace.check()
        counts = pair_counts(corpus)
        if not counts:
            break
        ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        pair, count = ordered[0]
        trace.emit("统计相邻对", "按语料中每个预分词的频率累计相邻对。频率相同按 Unicode 顺序选取。", {
            "top_pairs": [[*members, frequency] for members, frequency in ordered[:12]],
            "views": [view("table", "相邻符号对 · 频次最高 12 个", columns=["左符号", "右符号", "次数"],
                           rows=[[visible(a), visible(b), n] for (a, b), n in ordered[:12]], active=0)],
        }, {"候选对数": len(counts), "最高频次": count, "词表大小": len(vocabulary) + 1})
        combined = "".join(pair)
        vocabulary.setdefault(combined, len(vocabulary) + 1)
        next_corpus = Counter()
        for symbols, frequency in corpus.items():
            next_corpus[merge_pair(symbols, pair)] += frequency
        corpus = next_corpus
        merges.append(pair)
        trace.emit("合并最高频对", f"合并「{visible(pair[0])}」与「{visible(pair[1])}」，在各段内从左至右匹配。", {
            "pair": pair, "merged": combined, "token_id": vocabulary[combined], "rank": len(merges),
            "views": [view("tokens", "当前合并规则", items=[
                {"text": visible(pair[0])}, {"text": visible(pair[1])},
                {"text": visible(combined), "id": vocabulary[combined], "active": True},
            ]), view("table", "合并后的语料片段", columns=["符号序列", "频次"],
                       rows=[[" · ".join(map(visible, symbols)), n] for symbols, n in corpus.most_common(8)])],
        }, {"词表大小": len(vocabulary) + 1, "合并轮数": len(merges)})

    trace.emit("编码初始字符", "先用与训练相同的预分词规则得到初始字符，只在段内应用规则。", {
        "views": [token_view("编码输入", [(symbol, vocabulary.get(symbol, 0)) for symbol in text])],
    }, {"Token 数": len(text), "词表大小": len(vocabulary) + 1})

    def record(pair, pieces):
        pairs = [(token, vocabulary.get(token, 0)) for piece in pieces for token in piece]
        trace.emit("应用合并规则", f"按训练顺序应用「{visible(pair[0])} + {visible(pair[1])}」。", {
            "pair": pair, "tokens": pairs, "views": [token_view("编码中的 Token 边界", pairs)],
        }, {"Token 数": len(pairs), "词表大小": len(vocabulary) + 1})

    encoded = encode(text, merges, vocabulary, record)
    metrics = {
        "词表大小": len(vocabulary) + 1, "目标词表大小": params["target"], "合并轮数": len(merges),
        "输入字符数": len(text), "Token 数": len(encoded), "未知 Token 数": sum(i == 0 for _, i in encoded),
    }
    trace.emit("编码完成", "用最终词表查得 Token ID。没有合并候选时，词表可能小于目标大小。", {
        "tokens": encoded, "vocabulary": vocabulary, "merges": merges,
        "views": [token_view("Token 边界与 ID", encoded),
                  token_view("最终词表", [("<UNK>", 0), *vocabulary.items()])],
    }, metrics, event_type="complete")
    return {"tokens": encoded, "vocabulary": vocabulary, "merges": merges, "metrics": metrics}


EXHIBITS = [Exhibit(
    "bpe", "llm", "BPE 分词器", "BPE Tokenizer",
    "用相邻频次训练子词词表，再按学习顺序把输入文本编码成 Token ID。",
    "进阶", ["BPE", "Tokenizer", "子词", "Token ID"], [
        Param("corpus", "训练语料", "textarea", "low low low lower lower lowest newer newer wider\n算法 算法 算法博物馆",
              "最多 1,600 个字符。由词、空白和标点形成预分词边界。"),
        Param("target", "目标词表大小", "integer", 33, "包括未知 Token，必须不小于初始字符数加一。", 2, 128, 1),
        Param("text", "待编码文本", "textarea", "lower lowest 算法博物馆", "最多 160 个字符。未见过的字符编码为 ID 0。"),
    ], run, {
        "重叠符号对": {"corpus": "aaaaa aaaaa", "target": 7, "text": "aaaaa"},
        "中文词片段": {"corpus": "算法博物馆 算法 算法 算法实验", "target": 16, "text": "算法博物馆 算法研究"},
        "未知字符": {"corpus": "blue blue black", "target": 15, "text": "blue red"},
    }, "target", "tokens",
)]
