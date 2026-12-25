"""Tính sẵn và lưu vector token (đầu vào BERTScore) vào database, để lúc chấm điểm không phải chạy model lại.

Mỗi văn bản (câu CV, chức danh, tiêu chí JD) -> vector từng token ở tầng `layer` của bge-m3, bỏ token đặc biệt,
chuẩn hoá độ dài 1, lưu dạng float16 nén zstd trong bảng `cv_span_tokens` (CV) và `jd_criterion_tokens` (JD).
Văn bản đưa vào là bản đã chuẩn bị (`prepare_text.prepare`); vị trí token tính trên bản đã chuẩn bị.

Văn bản dài hơn `max_tokens` (512, tính cả hai token đặc biệt) được chia theo câu, mỗi câu một dòng với số thứ tự
`part` (0, 1, ...) cùng khoá. Một câu vẫn quá dài thì cắt ở `max_tokens`.

Vì sao lưu sẵn: chấm 300 CV cho một JD cần so hàng nghìn cặp câu; chạy model cho từng câu lúc đó sẽ mất hàng phút.
Lưu sẵn thì lúc chấm chỉ còn nhân ma trận.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import numpy as np

from cvmatch.shared.ai_models.encoder_interface import Encoder, TokenEmb

_SPECIAL_TOKENS = 2              # <s> đầu câu và </s> cuối câu
_NO_LIMIT = 8192                 # lần mã hoá đầu không cắt, để biết độ dài thật
SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+")   # tách câu sau dấu . ! ? ;


@dataclass
class StoredTokens:
    key: str             # span_key (CV) hoặc criterion_id (JD)
    part: int            # số thứ tự phần khi văn bản dài bị chia
    text: str            # văn bản đã chuẩn bị đưa vào model
    emb: TokenEmb


def token_matrix_version(encoder: Encoder, layer: int, max_tokens: int, *, mask_numbers: bool, canonicalize: bool) -> str:
    """Khoá phiên bản của vector token. Đổi model / tầng / cách chuẩn bị câu -> khoá mới, không trộn với dữ liệu cũ."""
    return f"{encoder.key()}/L{layer}/{max_tokens}/mask{int(mask_numbers)}/alias{int(canonicalize)}"


def encode_token_matrices(encoder: Encoder, items: list[tuple[str, str]], *, layer: int, max_tokens: int,
                 batch_size: int | None = None) -> list[StoredTokens]:
    """`items`: [(khoá, văn bản đã chuẩn bị)]. Trả về mọi phần của mọi văn bản, theo thứ tự đầu vào."""
    if not items:
        return []
    first_pass = encoder.token_embeddings([text for _, text in items], layer=layer, max_len=_NO_LIMIT,
                                          batch_size=batch_size)
    limit = max_tokens - _SPECIAL_TOKENS
    results: list[StoredTokens] = []
    long_parts: list[tuple[str, int, str, int]] = []      # (khoá, số thứ tự phần, câu, vị trí câu trong văn bản)
    for (key, text), embedding in zip(items, first_pass):
        if len(embedding.tokens) <= limit:
            results.append(StoredTokens(key, 0, text, embedding))
        else:
            sentences = [s for s in SENTENCE_SPLIT.split(text) if s.strip()] or [text]
            position = 0
            for part_number, sentence in enumerate(sentences):
                position = text.find(sentence, position)
                long_parts.append((key, part_number, sentence, max(position, 0)))
                position += len(sentence)
    if long_parts:
        embeddings = encoder.token_embeddings([sentence for _, _, sentence, _ in long_parts], layer=layer,
                                              max_len=max_tokens, batch_size=batch_size)
        for (key, part_number, sentence, offset), embedding in zip(long_parts, embeddings):
            # đổi vị trí token về vị trí trong văn bản đầy đủ (để tô màu đúng chỗ)
            embedding.offsets = [(a + offset, b + offset) for a, b in embedding.offsets]
            results.append(StoredTokens(key, part_number, sentence, embedding))
    return results


def pack_tokens(emb: TokenEmb) -> tuple[int, str, bytes]:
    """Đóng gói để lưu DB -> (số token, danh sách token dạng JSON, ma trận float16 đã nén zstd)."""
    import zstandard

    matrix = np.ascontiguousarray(emb.emb, dtype=np.float16)
    tokens = [[token, int(a), int(b)] for token, (a, b) in zip(emb.tokens, emb.offsets)]
    compressed = zstandard.ZstdCompressor(level=3).compress(matrix.tobytes())
    return len(emb.tokens), json.dumps(tokens, ensure_ascii=False), compressed


def unpack_tokens(n_tokens: int, tokens_json, blob: bytes, dim: int = 1024) -> TokenEmb:
    """Ngược lại với `pack`: đọc từ DB ra TokenEmb (ma trận float32)."""
    import zstandard

    tokens = json.loads(tokens_json) if isinstance(tokens_json, str) else tokens_json
    raw = zstandard.ZstdDecompressor().decompress(bytes(blob))
    if n_tokens:
        matrix = np.frombuffer(raw, dtype=np.float16).reshape(n_tokens, dim).astype(np.float32)
    else:
        matrix = np.zeros((0, dim), np.float32)
    return TokenEmb(tokens=[t[0] for t in tokens], offsets=[(t[1], t[2]) for t in tokens], emb=matrix)
