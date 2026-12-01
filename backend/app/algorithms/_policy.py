"""Shared probability and clipped-objective calculations for policy exhibits."""

import numpy as np


def log_softmax(logits):
    shifted = logits - logits.max(axis=-1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=-1, keepdims=True))


def clipped_surrogate(ratios, advantages, epsilon):
    raw = ratios * advantages
    bounded = np.clip(ratios, 1 - epsilon, 1 + epsilon) * advantages
    terms = np.minimum(raw, bounded)
    # 优势为正时上界截断，优势为负时下界截断。
    flat = ((advantages > 0) & (ratios > 1 + epsilon)) | ((advantages < 0) & (ratios < 1 - epsilon))
    return raw, bounded, terms, flat
