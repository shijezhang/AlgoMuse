import pytest

from app.algorithms.bpe import encode, merge_pair, pair_counts, pretokenize
from app.core import InputError
from app.engine import execute
from app.registry import REGISTRY


def test_bpe_nonoverlap_and_frequency():
    from collections import Counter
    source = Counter(pretokenize("aaaa aaaa"))
    assert pair_counts(source)[("a", "a")] == 6
    assert merge_pair(tuple("aaaaa"), ("a", "a")) == ("aa", "aa", "a")


def test_bpe_exact_ids_training_order_unknown_and_boundaries():
    out = execute(REGISTRY["bpe"], {"corpus": "ab ab ab abc", "target": 7, "text": "ab abc z"}, 10)["result"]
    assert out["merges"] == [["a", "b"], ["ab", "c"]]
    assert out["tokens"] == [["ab", 5], [" ", 1], ["abc", 6], [" ", 1], ["z", 0]]
    assert encode("ab#a", [("a", "b"), ("b", "#")], {"ab": 3, "#": 2, "a": 1}) == [("ab", 3), ("#", 2), ("a", 1)]
    assert out["metrics"]["未知 Token 数"] == 1


def test_bpe_rejects_too_small_vocabulary():
    with pytest.raises(InputError):
        execute(REGISTRY["bpe"], {"corpus": "ab cd", "target": 4}, 9)


def test_position_values_and_layer_norm():
    import numpy as np
    from app.algorithms.transformer import layer_norm, positions
    np.testing.assert_array_equal(positions([0], 6), [[0, 1, 0, 1, 0, 1]])
    np.testing.assert_allclose(positions([1], 4), [[np.sin(1), np.cos(1), np.sin(.01), np.cos(.01)]])
    values = layer_norm(np.array([[1., 2., 3.], [10., 10., 10.]]))
    np.testing.assert_allclose(values.mean(axis=1), 0, atol=1e-12)
    np.testing.assert_allclose(values[1], 0)


def test_transformer_causality_shape_and_training():
    import numpy as np
    from app.algorithms.transformer import DenseOps, forward, make_decoder
    decoder = make_decoder(np.random.default_rng(11), 8, 8, 4, 3)
    a, _, _ = forward(decoder, [1, 2, 3, 4], DenseOps())
    b, _, _ = forward(decoder, [1, 2, 3, 5], DenseOps())
    np.testing.assert_allclose(a[:-1], b[:-1], atol=1e-12)
    assert a.shape == (4, 8)
    assert not np.allclose(a[-1], b[-1])
    result = execute(REGISTRY["transformer"], {"train_steps": 12}, 9)["result"]
    curve = result["training"]
    assert curve[-1][1] < curve[0][1]
    np.testing.assert_allclose(np.sum(result["probabilities"], axis=1), 1)


@pytest.mark.parametrize("seed,layers,heads", [(1, 1, 1), (11, 2, 2), (65, 3, 4)])
def test_kv_cache_logits_macs_and_exact_data_bytes(seed, layers, heads):
    import numpy as np
    d, vocab, p, generated = 8, 12, 4, 5
    result = execute(REGISTRY["kv-cache"], {"layers": layers, "heads": heads, "generation": generated}, seed)["result"]
    np.testing.assert_allclose(result["baseline_logits"], result["cached_logits"], atol=2e-12, rtol=1e-12)
    baseline = cache = 0
    for index, step in enumerate(result["operations"]):
        context = p + index
        new_tokens = p if index == 0 else 1
        def macs(q):
            return layers * (8*q*d*d + 2*q*context*d) + q*d*vocab
        baseline += macs(context)
        cache += macs(new_tokens)
        assert step["无缓存 MAC（累积）"] == baseline
        assert step["有缓存 MAC（累积）"] == cache
        assert step["K/V 张量字节"] == 2*layers*context*d*8
        assert step["Greedy 一致"] is True
