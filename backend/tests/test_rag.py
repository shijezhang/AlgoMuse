from collections import Counter
import math

import numpy as np
import pytest

from app.algorithms import rag
from app.core import InputError
from app.engine import execute


def evaluate(params=None, seed=42):
    return execute(rag.EXHIBITS[0], params or {}, seed)


@pytest.mark.parametrize("size,overlap", [(3, 0), (3, 1), (3, 2), (20, 5)])
def test_chunking_preserves_every_character_and_exact_overlap(size, overlap):
    text = "a快BC取ghi10"
    chunks = rag.chunk_document("a", text, size, overlap)
    expected = set(range(len(text)))
    covered = {offset for chunk in chunks for offset in range(chunk.start, chunk.end)}
    assert covered == expected
    assert chunks[0].start == 0
    assert chunks[-1].end == len(text)
    assert len({chunk.id for chunk in chunks}) == len(chunks)
    for chunk in chunks:
        assert chunk.text == text[chunk.start:chunk.end]
        assert 0 < len(chunk.text) <= size
    for first, second in zip(chunks, chunks[1:]):
        assert first.end - second.start == overlap
    assert rag.chunk_document("a", "", size, overlap) == []


def test_tokenization_normalizes_unicode_and_preserves_chinese_bigrams():
    assert rag.tokenize("Ａgent-2，向量，索引 IN") == [
        "agent", "2", "向", "量", "向量", "索", "引", "索引", "in",
    ]


def test_tfidf_rank_and_scores_match_independent_dense_cosine():
    run = evaluate({"method": "tfidf"})
    corpus_spans = run["events"][1]["state"]["chunks"]
    terms = [Counter(rag.tokenize(row[-1])) for row in corpus_spans]
    queries = Counter(rag.tokenize(run["params"]["query"]))
    vocabulary = sorted(set().union(*map(set, terms)))
    counts = np.array([[counter[word] for word in vocabulary] for counter in terms])
    idf = np.log((1 + len(terms)) / (1 + np.count_nonzero(counts, axis=0))) + 1
    docs = counts * idf
    query = np.array([queries[word] for word in vocabulary]) * idf
    scores = (docs @ query) / (np.linalg.norm(docs, axis=1) * np.linalg.norm(query))
    ordered = sorted(range(len(scores)), key=lambda i: -scores[i])[:run["params"]["top_k"]]
    result = run["result"]
    assert [row["id"] for row in result["top_k"]] == [corpus_spans[i][0] for i in ordered]
    assert [row["score"] for row in result["top_k"]] == pytest.approx(scores[ordered])


def test_bm25_matches_manual_term_saturation_with_length_adjustment():
    run = evaluate({"method": "bm25", "query": "gradient Adam Adam", "chunk_size": 180, "overlap": 0})
    rows = run["events"][1]["state"]["chunks"]
    counts = [Counter(rag.tokenize(row[-1])) for row in rows]
    lengths = [sum(counter.values()) for counter in counts]
    mean = sum(lengths) / len(lengths)
    opt = next(i for i, row in enumerate(rows) if row[1] == "opt")
    tf = counts[opt]["adam"]
    assert tf == 1 and not any(counter["gradient"] for counter in counts)
    expected_idf = math.log(1 + (len(rows) - 1 + .5) / (1 + .5))
    k1, b = run["params"]["k1"], run["params"]["b"]
    expected = expected_idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lengths[opt] / mean))
    top = run["result"]["top_k"]
    assert len(top) == 1 and top[0]["document"] == "opt"
    assert top[0]["score"] == pytest.approx(expected)


@pytest.mark.parametrize("method", ["tfidf", "bm25"])
def test_zero_match_produces_empty_context_and_no_precision_claim(method):
    result = evaluate({"query": "unmatchablex166", "method": method})["result"]
    assert result["top_k"] == []
    assert result["context"] == ""
    assert "无匹配片段" in result["prompt"]
    assert "没有找到" in result["mock_output"]
    assert "文档级 Precision" not in result["metrics"]


def test_ranked_chunks_are_quoted_and_metrics_use_distinct_documents():
    run = evaluate()
    result = run["result"]
    ranks = result["top_k"]
    assert result["mock_output"].endswith(ranks[0]["text"])
    for row in ranks:
        assert row["text"] == rag.CORPUS[row["document"]][1][row["start"]:row["end"]]
        assert row["text"] in result["prompt"]
    expected = set(result["expected_documents"])
    returned = {row["document"] for row in ranks}
    assert result["metrics"]["文档级 Precision"] == len(expected & returned) / len(returned)
    assert result["metrics"]["文档级 Recall"] == len(expected & returned) / len(expected)
    assert run["events"][-1]["state"]["views"][2]["text"] == result["prompt"]


@pytest.mark.parametrize("params", [
    {"query": " "},
    {"query": "？！？"},
    {"query": "向" * 251},
    {"chunk_size": 18, "overlap": 18},
])
def test_invalid_retrieval_parameters_rejected(params):
    with pytest.raises(InputError):
        evaluate(params)


def test_max_overlap_trace_is_bounded_and_rankings_are_reproducible():
    settings = {"chunk_size": 18, "overlap": 17, "top_k": 8}
    first, second = evaluate(settings, 42), evaluate(settings, 12)
    assert first["events"] == second["events"]
    assert first["result"] == second["result"]
    assert first["result"]["metrics"]["片段数"] > 100
    assert len(first["events"][1]["state"]["views"][0]["rows"]) == rag.TABLE_ROWS
