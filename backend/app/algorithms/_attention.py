"""Scaled dot-product attention used by the Attention and Decoder exhibits."""

from operator import matmul

import numpy as np

from ..core import softmax


def causal_mask(query_positions, key_count):
    return np.arange(key_count)[None, :] > np.asarray(query_positions)[:, None]


def scaled_dot_product(query, key, value, mask, *, multiply=matmul):
    raw = multiply(query, key.T)
    scaled = raw / np.sqrt(query.shape[-1])
    # Blocked logits have zero probability after softmax.
    weights = softmax(np.where(mask, -np.inf, scaled))
    return raw, scaled, weights, multiply(weights, value)
