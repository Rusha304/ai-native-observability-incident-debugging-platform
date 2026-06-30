"""Local deterministic hash-based embeddings."""

import hashlib
import math
import re
from typing import Iterable

EMBEDDING_DIM = 384


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def embed_text(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    vector = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        return vector
    for token in tokens:
        digest = hashlib.sha256(token.encode()).digest()
        for i in range(dim):
            byte_val = digest[i % len(digest)]
            vector[i] += (byte_val / 255.0) - 0.5
    norm = math.sqrt(sum(v * v for v in vector))
    if norm > 0:
        vector = [v / norm for v in vector]
    return vector


def embed_batch(texts: Iterable[str], dim: int = EMBEDDING_DIM) -> list[list[float]]:
    return [embed_text(t, dim) for t in texts]
