"""以本地语料展示稀疏向量检索、BM25、上下文装配与模拟生成。"""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

from ..core import Exhibit, InputError, Param, view


CORPUS = {
    "opt": ("梯度下降与优化器",
            "梯度下降沿负梯度方向更新参数。学习率决定单步更新幅度。学习率太大时，参数可能跨过损失最低点，反复震荡甚至发散。"
            "学习率太小时，损失下降缓慢。Momentum 累积历史梯度，Adam 使用一阶矩和二阶矩调整更新。"
            "观察损失曲线与梯度范数能帮助定位优化异常。"),
    "cluster": ("K-Means 聚类",
                "K-Means 将样本分配给最近的质心，然后用簇内样本的平均位置更新质心。Inertia 是簇内平方距离和。"
                "在相同质心与分配的交替更新中，目标值不会增加。K-Means++ 让距现有质心更远的点有更大的初始抽样概率。"
                "聚类数量和输入特征的量纲都会影响结果。"),
    "attention": ("自注意力的权重",
                  "自注意力先由输入得到 Q、K、V 三个矩阵。用查询向量与键向量做缩放点积，再按行执行 Softmax，得到权重。"
                  "对值向量加权求和得到输出。因果遮罩屏蔽未来位置，所以生成时当前位置只能访问当前和之前的位置。"
                  "多头注意力让不同特征子空间各自计算权重。"),
    "cache": ("KV Cache 的复用",
              "Transformer 自回归推理中，KV Cache 缓存历史上下文在每一层的 K 和 V 张量。预填充阶段写入提示词对应的键和值。"
              "解码阶段只为新 Token 计算本层的查询、键和值，并复用历史键和值做注意力。"
              "缓存随上下文增长而占用更多内存，减少的是历史投影与前缀的重复计算。"),
    "retrieval": ("稀疏向量与检索",
                  "TF-IDF 给高频且少见于其他文档的词项更大的权重。文本向量通常非常稀疏，未出现的词项权重为零。"
                  "余弦相似度衡量查询向量与文档向量方向的接近程度。BM25 还引入词频饱和和片段长度归一化。"
                  "RAG 用检索结果构建上下文，后续生成可以基于这些证据，也可能误读或超出证据。"),
    "agent": ("工具调用与执行循环",
              "Agent 的执行循环可分为任务输入、规划、选择动作、调用工具、处理观察和判断是否终止。"
              "工具输出可以写入工作记忆。出现工具错误时，可限次重试，或根据失败原因换一个可用工具。"
              "最大执行步数可避免无法终止的重复动作。规则策略的行为由预设条件决定。"),
}
RELEVANCE = {
    "梯度下降的学习率太大会怎样？": {"opt"},
    "KV Cache 复用什么张量？": {"cache"},
    "Agent 工具调用失败如何重试？": {"agent"},
    "TF-IDF 余弦相似度如何用于检索？": {"retrieval"},
}
METHODS = {"tfidf": "TF-IDF 稀疏余弦", "bm25": "BM25"}
TABLE_ROWS = 80
TERM_PATTERN = re.compile(r"[a-z0-9]+|[\u3400-\u4dbf\u4e00-\u9fff]+")
CJK_PATTERN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


@dataclass(frozen=True)
class Chunk:
    document: str
    start: int
    end: int
    text: str

    @property
    def id(self):
        return f"{self.document}:{self.start}"


def chunk_document(doc_id, text, size, overlap):
    if not 0 <= overlap < size:
        raise InputError("Chunk Overlap 必须小于 Chunk Size。")
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        chunks.append(Chunk(doc_id, start, end, text[start:end]))
        if end == len(text):
            break
        start = end - overlap
    return chunks


def tokenize(text):
    """ASCII 连续字母与数字成词，汉字串提取单字和二元片段。"""
    terms = []
    text = unicodedata.normalize("NFKC", text).lower()
    for span in TERM_PATTERN.findall(text):
        if CJK_PATTERN.fullmatch(span[0]):
            terms.extend(span)
            terms.extend(span[i:i + 2] for i in range(len(span) - 1))
        else:
            terms.append(span)
    return terms


def l2_norm(vector):
    return math.sqrt(sum(value * value for value in vector.values()))


def vectorize(counts, idf):
    return {term: count * idf[term] for term, count in counts.items() if term in idf}


def cosine_scores(query, vectors):
    query_norm = l2_norm(query)
    for vector in vectors:
        both = {term: query_weight * vector[term] for term, query_weight in query.items() if term in vector}
        norm_product = query_norm * l2_norm(vector)
        contributions = {term: value / norm_product for term, value in both.items()} if norm_product else {}
        yield sum(contributions.values()), contributions


def bm25_scores(query, term_counts, idf, k1, b):
    lengths = [sum(counts.values()) for counts in term_counts]
    mean_length = sum(lengths) / len(lengths)
    for counts, length in zip(term_counts, lengths):
        contributions = {}
        if mean_length:
            normalization = k1 * (1 - b + b * length / mean_length)
            for term in query:
                term_count = counts.get(term)
                if term_count:
                    contributions[term] = idf[term] * term_count * (k1 + 1) / (term_count + normalization)
        yield sum(contributions.values()), contributions


def build_prompt(query, matches):
    context = "\n\n".join(
        f"[{i}] {CORPUS[chunk.document][0]} · {chunk.id} · 字符 {chunk.start}–{chunk.end}\n{chunk.text}"
        for i, (chunk, _) in enumerate(matches, start=1)
    )
    prompt = ("请根据给出的上下文回答问题，提供片段编号作为引用。"
              "如上下文不足，说明缺少证据。\n\n"
              f"上下文\n{context or '（无匹配片段）'}\n\n问题\n{query}")
    return context, prompt


def score_plot(rows, method):
    title = "Top-K 余弦相似度" if method == "tfidf" else "Top-K BM25 得分"
    if not rows:
        return view("table", "无匹配片段", columns=["状态"], rows=[["没有片段与查询词项重合。"]])
    return view("bars", title, labels=[chunk.id for chunk, _ in rows], values=[score for _, score in rows])


def excerpts(counter, limit=8):
    top = sorted(counter.items(), key=lambda item: (-item[1], item[0]))[:limit]
    return " · ".join(f"{word}={weight:.4g}" for word, weight in top)


def inspection_table(title, columns, rows):
    if len(rows) > TABLE_ROWS:
        title = f"{title} · 前 {TABLE_ROWS}/{len(rows)} 行"
    return view("table", title, columns=columns, rows=rows[:TABLE_ROWS])


def run(params, trace):
    query = params["query"].strip()
    if not 1 <= len(query) <= 250 or not tokenize(query):
        raise InputError("请输入 1–250 个字符的问题，至少含一个汉字、英文字母或数字。")
    size, overlap = params["chunk_size"], params["overlap"]
    method = params["method"]
    if overlap >= size:
        raise InputError("Chunk Overlap 必须小于 Chunk Size。")

    trace.emit(
        "读取本地文档", "实验从 Python 模块内的小型中文教学语料读取正文。",
        {"views": [view("table", "本地文档", columns=["ID", "文档标题", "正文", "字符数"], rows=[
            [doc_id, title, text, len(text)] for doc_id, (title, text) in CORPUS.items()
        ])]}, {"文档数": len(CORPUS)},
    )

    chunks = [chunk for doc_id, (_, text) in CORPUS.items() for chunk in chunk_document(doc_id, text, size, overlap)]
    chunk_metrics = {"文档数": len(CORPUS), "片段数": len(chunks), "分块字符数": size, "重叠字符数": overlap}
    chunk_rows = [[chunk.id, chunk.document, chunk.start, chunk.end, chunk.text] for chunk in chunks]
    trace.emit(
        "切分与重叠", "分别对每篇文档按字符切块，下一块从当前结尾向前重叠；位置为左闭右开区间。",
        {"chunks": chunk_rows, "views": [inspection_table(
            "切块结果", ["片段 ID", "文档 ID", "起点", "终点", "原文"], chunk_rows,
        )]}, chunk_metrics,
    )

    counts = [Counter(tokenize(chunk.text)) for chunk in chunks]
    df = Counter(term for counter in counts for term in counter)
    n = len(chunks)
    query_counts = Counter(tokenize(query))
    if method == "tfidf":
        idf = {term: math.log((1 + n) / (1 + freq)) + 1 for term, freq in df.items()}
        vectors = [vectorize(counter, idf) for counter in counts]
        query_vector = vectorize(query_counts, idf)
        scored = cosine_scores(query_vector, vectors)
        index_members = vectors
        index_title = "TF-IDF 稀疏索引向量"
        description = "以片段为文档单位计算文档频次。将词频乘平滑 IDF，得到稀疏词法向量。"
    else:
        idf = {term: math.log1p((n - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()}
        query_vector = {term: 1 for term in query_counts if term in idf}
        scored = bm25_scores(query_vector, counts, idf, params["k1"], params["b"])
        index_members = counts
        index_title = "BM25 词项计数索引"
        description = "以片段为文档单位建立词项计数，记录文档频次、片段长度与 BM25 IDF。"
    trace.emit(
        "分词与索引", description + "表显示每个片段最多 8 个权重最高的词项，Trace 可检查完整数据。",
        {"index": {chunk.id: values for chunk, values in zip(chunks, index_members)},
         "document_frequency": dict(df), "idf": idf,
         "views": [inspection_table(index_title, ["片段 ID", "词项数（含重复）", "向量项", "L2 范数", "索引项预览"],
                        [[chunk.id, sum(counter.values()), len(vector), l2_norm(vector), excerpts(vector)]
                              for chunk, counter, vector in zip(chunks, counts, index_members)])]},
        {**chunk_metrics, "词表大小": len(df)},
    )

    trace.check()
    scores = list(scored)
    ranking = sorted(range(len(chunks)), key=lambda i: -scores[i][0])
    positive = [i for i in ranking if scores[i][0] > 0]
    top = positive[:params["top_k"]]
    matches = [(chunks[i], scores[i][0]) for i in top]
    score_metrics = {"查询词项数": len(query_counts), "词表内查询词项": len(query_vector), "正分片段": len(positive)}
    trace.emit(
        "查询与排序",
        "查询使用相同分词规则。按真实得分降序排序，并列按语料顺序。零分片段不进入上下文。",
        {"query_terms": dict(query_counts), "query_vector": query_vector,
         "ranked_scores": [[chunks[i].id, scores[i][0]] for i in ranking], "views": [
            inspection_table("候选排名", ["排名", "片段 ID", "文档", "得分", "词项贡献前 8 项"], [
                [rank, chunks[i].id, CORPUS[chunks[i].document][0], scores[i][0], excerpts(scores[i][1])]
                for rank, i in enumerate(ranking, 1)
            ]),
            inspection_table("查询词项权重", ["词项", "计数", "检索权重"], [
                [term, count, query_vector.get(term, 0)] for term, count in query_counts.items()
            ]),
        ]}, score_metrics,
    )

    context, prompt = build_prompt(query, matches)
    ranked_chunks = [
        {"rank": rank, "id": chunk.id, "document": chunk.document, "start": chunk.start,
         "end": chunk.end, "text": chunk.text, "score": score}
        for rank, (chunk, score) in enumerate(matches, 1)
    ]
    retrieved_docs = {chunk.document for chunk, _ in matches}
    metrics = {**chunk_metrics, **score_metrics, "召回片段": len(matches), "召回文档": len(retrieved_docs),
               "上下文字符数": len(context)}
    if query in RELEVANCE:
        relevant = RELEVANCE[query]
        hits = len(retrieved_docs & relevant)
        metrics["文档级 Precision"] = hits / len(retrieved_docs) if retrieved_docs else 0.0
        metrics["文档级 Recall"] = hits / len(relevant)
    retrieved_view = view("table", "Top-K 上下文片段", columns=["排名", "片段 ID", "检索得分", "片段原文"],
                          rows=[[row["rank"], row["id"], row["score"], row["text"]] for row in ranked_chunks])
    prompt_view = view("text", "构建后的 Prompt", text=prompt)
    chart = score_plot(matches, method)
    trace.emit(
        "组装上下文",
        "按排名给片段编号并拼入上下文，附上标题、字符偏移和用户问题。"
        + ("此固定问题有人工标注文档，可计算文档级 Precision 和 Recall。" if query in RELEVANCE else ""),
        {"top_k": ranked_chunks, "context": context, "prompt": prompt,
         "views": [chart, retrieved_view, prompt_view]}, metrics,
    )

    mock_output = (
        f"最相关片段原文 [1]：{matches[0][0].text}" if matches
        else "本地语料没有找到和问题词项重合的片段。"
    )
    trace.emit(
        "Mock Generator",
        "固定模板展示首个检索片段，方便追踪来源。此环节使用规则，无大模型推理。",
        {"mock_output": mock_output, "views": [chart, retrieved_view, prompt_view,
            view("text", "Mock Generator · 固定模板", text=mock_output)]},
        metrics, event_type="complete",
    )
    return {"metrics": metrics, "method": method, "top_k": ranked_chunks, "context": context,
            "prompt": prompt, "mock_output": mock_output,
            "expected_documents": sorted(RELEVANCE[query]) if query in RELEVANCE else None}


EXHIBITS = [Exhibit(
    "rag", "agent", "RAG 检索增强生成", "Retrieval-Augmented Generation",
    "切分本地文档，比较稀疏向量余弦与 BM25，检查检索片段如何进入 Prompt。",
    "进阶", ["检索", "RAG", "向量检索", "TF-IDF", "BM25"], [
        Param("query", "检索问题", "textarea", "梯度下降的学习率太大会怎样？", "在本地教学语料中检索，最多 250 个字符。"),
        Param("method", "检索方式", "select", "tfidf", "TF-IDF 使用稀疏余弦。BM25 考虑词频饱和与长度。", options=METHODS),
        Param("chunk_size", "Chunk Size", "integer", 56, "每个片段的最大字符数。", 18, 180, 1),
        Param("overlap", "Chunk Overlap", "integer", 12, "相邻片段重叠的字符数，必须小于片段长度。", 0, 32, 1),
        Param("top_k", "Top-K", "integer", 4, "最多召回多少个正分片段。", 1, 8, 1),
        Param("k1", "BM25 k₁", "number", 1.2, "词频饱和系数，仅在 BM25 生效。", 0.2, 3, 0.1),
        Param("b", "BM25 b", "number", 0.75, "片段长度归一化强度，仅在 BM25 生效。", 0, 1, 0.01),
    ], run, {
        "学习率与梯度下降": {},
        "KV Cache · TF-IDF": {"query": "KV Cache 复用什么张量？"},
        "工具失败 · BM25": {"query": "Agent 工具调用失败如何重试？", "method": "bm25"},
        "短片段 · 无重叠": {"chunk_size": 24, "overlap": 0},
        "无匹配": {"query": "xylophone"},
    }, "method", "bars",
)]
