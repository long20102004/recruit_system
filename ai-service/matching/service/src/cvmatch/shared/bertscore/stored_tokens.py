"""Ma tran token BERTScore luu san (thiet ke rerank muc 5, 15.2; bang `cv_span_tokens`, `jd_criterion_tokens`).

Moi van ban (span CV, chuc danh, tieu chi JD) -> hidden state lop `layer` cua bge-m3, bo <s>/</s>, chuan L2,
luu float16 nen zstd. Van ban dau vao la ban da `bertscore.prepare` (doi alias, che so) cua `text_raw`; offset
token tinh tren van ban da chuan bi (`Prepared.to_raw_span` doi ve `text_raw` khi to sang).

Van ban dai hon `max_tokens` (512, tinh ca hai token dac biet) duoc chia theo cau: moi phan mot dong `part`
(0, 1, ...) cung `span_key`. Cau don le van qua dai -> cat o `max_tokens`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import numpy as np

from cvmatch.shared.ai_models.encoder_interface import Encoder, TokenEmb

_SPECIAL = 2          # <s>, </s>
_LONG = 8192          # lan ma hoa dau: khong cat, de biet do dai that
_SENT_RE = re.compile(r"(?<=[.!?;])\s+")


@dataclass
class StoredTokens:
    key: str             # span_key (CV) hoac criterion_id (JD)
    part: int
    text: str            # van ban da chuan bi dua vao model
    emb: TokenEmb


def model_rev(encoder: Encoder, layer: int, max_tokens: int, *, mask_numbers: bool, canonicalize: bool) -> str:
    """Khoa phien ban ma tran token: doi model / lop / cach chuan bi -> khoa moi, khong tron."""
    return f"{encoder.key()}/L{layer}/{max_tokens}/mask{int(mask_numbers)}/alias{int(canonicalize)}"


def encode_texts(encoder: Encoder, items: list[tuple[str, str]], *, layer: int, max_tokens: int,
                 batch_size: int | None = None) -> list[StoredTokens]:
    """`items`: (key, van ban da chuan bi). Tra ve moi phan cua moi van ban, theo thu tu dau vao."""
    if not items:
        return []
    first = encoder.token_embeddings([t for _, t in items], layer=layer, max_len=_LONG, batch_size=batch_size)
    limit = max_tokens - _SPECIAL
    out: list[StoredTokens] = []
    long_parts: list[tuple[str, int, str]] = []
    for (key, text), emb in zip(items, first):
        if len(emb.tokens) <= limit:
            out.append(StoredTokens(key, 0, text, emb))
        else:
            sents = [s for s in _SENT_RE.split(text) if s.strip()] or [text]
            pos = 0
            for k, s in enumerate(sents):
                pos = text.find(s, pos)
                long_parts.append((key, k, s, max(pos, 0)))
                pos += len(s)
    if long_parts:
        embs = encoder.token_embeddings([s for _, _, s, _ in long_parts], layer=layer, max_len=max_tokens,
                                        batch_size=batch_size)
        for (k, p, s, off), e in zip(long_parts, embs):
            # offset doi ve van ban day du da chuan bi (de to sang dung cho trong span goc)
            e.offsets = [(a + off, b + off) for a, b in e.offsets]
            out.append(StoredTokens(k, p, s, e))
    return out


def pack(emb: TokenEmb) -> tuple[int, str, bytes]:
    """-> (n_tokens, tokens_json, zstd(float16))."""
    import zstandard

    mat = np.ascontiguousarray(emb.emb, dtype=np.float16)
    toks = [[t, int(a), int(b)] for t, (a, b) in zip(emb.tokens, emb.offsets)]
    return len(emb.tokens), json.dumps(toks, ensure_ascii=False), zstandard.ZstdCompressor(level=3).compress(mat.tobytes())


def unpack(n_tokens: int, tokens_json, blob: bytes, dim: int = 1024) -> TokenEmb:
    import zstandard

    toks = json.loads(tokens_json) if isinstance(tokens_json, str) else tokens_json
    raw = zstandard.ZstdDecompressor().decompress(bytes(blob))
    mat = np.frombuffer(raw, dtype=np.float16).reshape(n_tokens, dim).astype(np.float32) if n_tokens else \
        np.zeros((0, dim), np.float32)
    return TokenEmb(tokens=[t[0] for t in toks], offsets=[(t[1], t[2]) for t in toks], emb=mat)
