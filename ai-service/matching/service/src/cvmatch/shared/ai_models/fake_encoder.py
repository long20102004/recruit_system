"""Encoder giả để chạy test không cần GPU hay tải model.

Cùng cách gọi với bge-m3 nhưng vector được sinh CỐ ĐỊNH từ mã băm của từng từ, nên chạy lại luôn ra cùng kết quả:
- Mỗi từ có một vector ngẫu nhiên cố định (hạt giống = mã băm MD5 của từ).
- Vector đoạn văn = tổng vector các từ -> hai câu có chung nhiều từ thì gần nhau.
- Mỗi từ là một token; hai từ giống nhau có cosine = 1.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from functools import lru_cache

import numpy as np

from cvmatch.shared.ai_models.encoder_interface import EncodeResult, TokenEmb, l2_normalize

# một "từ" là chuỗi chữ / số liền nhau, hoặc một dấu câu đứng riêng
_WORD_PATTERN = re.compile(r"\w+|[^\w\s]", re.UNICODE)


@lru_cache(maxsize=100_000)
def _word_vector(word: str, dim: int) -> np.ndarray:
    seed = int.from_bytes(hashlib.md5(word.encode("utf-8")).digest()[:8], "little")
    vector = np.random.default_rng(seed).standard_normal(dim).astype(np.float32)
    vector /= np.linalg.norm(vector)
    vector.setflags(write=False)
    return vector


class FakeEncoder:
    def __init__(self, dim: int = 1024, key: str = "fake@0"):
        self.dim = dim
        self._key = key

    def key(self) -> str:
        return self._key

    def encode(self, texts: list[str], batch_size: int | None = None, *,
               max_tokens: int | None = None) -> EncodeResult:
        dense = np.zeros((len(texts), self.dim), dtype=np.float32)
        sparse: list[dict[str, float]] = []
        for row, text in enumerate(texts):
            words = [w.lower() for w in _WORD_PATTERN.findall(text or "") if w.strip() and re.match(r"\w", w)]
            if max_tokens is not None:
                words = words[:max_tokens]
            for word in words:
                dense[row] += _word_vector(word, self.dim)
            if not words:  # văn bản rỗng: dùng một vector cố định thay vì vector 0 (để vẫn chuẩn hoá được)
                dense[row] = _word_vector("<empty>", self.dim)
            counts = Counter(words)
            total = sum(counts.values()) or 1
            sparse.append({word: round(count / total, 4) for word, count in counts.items()})
        return EncodeResult(dense=l2_normalize(dense), sparse=sparse)

    def token_embeddings(self, texts: list[str], layer: int = 24, max_len: int = 2048,
                         batch_size: int | None = None) -> list[TokenEmb]:
        results = []
        for text in texts:
            tokens, offsets = [], []
            for match in _WORD_PATTERN.finditer(text or ""):
                tokens.append(match.group(0))
                offsets.append((match.start(), match.end()))
            tokens, offsets = tokens[:max_len], offsets[:max_len]
            vectors = (np.stack([_word_vector(token.lower(), self.dim) for token in tokens])
                       if tokens else np.zeros((0, self.dim), dtype=np.float32))
            results.append(TokenEmb(tokens=tokens, offsets=offsets, emb=vectors))
        return results
