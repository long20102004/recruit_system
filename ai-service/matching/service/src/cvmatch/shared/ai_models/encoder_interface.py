"""Mô tả chung của một encoder (model biến văn bản thành vector), để bge-m3 thật và encoder giả dùng thay nhau.

Encoder cho ba loại kết quả:
- `encode(...).dense`: MỘT vector cho cả đoạn văn (dùng để tìm CV có nội dung gần JD, bước 2).
- `encode(...).sparse`: trọng số từng từ (từ quan trọng có trọng số cao).
- `token_embeddings(...)`: MỘT vector cho MỖI token (mảnh từ) trong câu, đầu vào của BERTScore (bước 3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass
class EncodeResult:
    dense: np.ndarray                 # mảng (số văn bản, số chiều) float32, mỗi hàng có độ dài 1
    sparse: list[dict[str, float]]    # mỗi văn bản: {từ: trọng số}


@dataclass
class TokenEmb:
    """Vector của từng token trong MỘT câu. Đã bỏ token đặc biệt đầu / cuối câu; mỗi vector có độ dài 1."""

    tokens: list[str]
    offsets: list[tuple[int, int]]    # vị trí (ký tự đầu, ký tự cuối) của token trong câu gốc
    emb: np.ndarray                   # mảng (số token, số chiều) float32


class Encoder(Protocol):
    dim: int                          # số chiều của vector (bge-m3: 1024)

    def key(self) -> str:
        """Tên + phiên bản model ghi kèm mỗi bản ghi, vd 'bge-m3@5617a9f61b'."""
        ...

    def encode(self, texts: list[str], batch_size: int | None = None, *,
               max_tokens: int | None = None) -> EncodeResult: ...

    def token_embeddings(self, texts: list[str], layer: int = 24, max_len: int = 2048,
                         batch_size: int | None = None) -> list[TokenEmb]: ...


def l2_normalize(vectors: np.ndarray, axis: int = -1) -> np.ndarray:
    """Chia mỗi vector cho độ dài của nó để độ dài = 1. Khi đó tích vô hướng hai vector chính là cosine."""
    norms = np.linalg.norm(vectors, axis=axis, keepdims=True)
    return vectors / np.maximum(norms, 1e-12)
