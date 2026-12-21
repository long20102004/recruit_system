"""Tao vector tai lieu va ma tran token cho tung span CV."""

from __future__ import annotations

import numpy as np

from cvmatch.shared.settings import AppConfig
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.ai_models import Encoder
from cvmatch.shared.bertscore.stored_tokens import encode_texts, model_rev, pack
from cvmatch.stage1_prepare_documents.cv.cv_record import CvRecord, SpanTokens
from cvmatch.shared.bertscore.prepare_text import prepare


def embed_records(records: list[CvRecord], encoder: Encoder, batch_size: int | None = None, *,
                  cfg: AppConfig, matcher: SkillMatcher | None = None, ctx=None) -> None:
    if not records:
        return
    if ctx is not None:   # M12 D-2: gan nhom nghe du phong bang bge-m3 truoc khi ghi cv_role_fit
        from cvmatch.stage1_prepare_documents.cv.step08_annotate_for_matching import role_fallback

        role_fallback(records, encoder, ctx)
    docs = encoder.encode([r.embed_text or "" for r in records], batch_size,
                          max_tokens=cfg.retrieve.semantic.max_tokens)
    for record, dense in zip(records, docs.dense):
        record.vectors = {"embed_model": encoder.key(), "doc_dense": dense.astype(np.float16)}
    embed_span_tokens(records, encoder, cfg, matcher, batch_size)


def span_texts(rec: CvRecord, cfg: AppConfig) -> list[tuple[str, str]]:
    """(span_key, text_raw) can ma tran token: gach trong `span_scope` + chuc danh tung muc kinh nghiem."""
    scope = set(cfg.rerank.bertscore.span_scope)
    out = [(b.span_id, b.text_raw) for b in rec.bullets if b.section in scope and b.span_id]
    out += [(f"title:E{e.idx}", e.title_raw) for e in rec.experiences
            if e.section == "experience" and e.title_raw and e.title_raw.strip()]
    return out


def embed_span_tokens(records: list[CvRecord], encoder: Encoder, cfg: AppConfig, matcher: SkillMatcher | None,
                      batch_size: int | None = None) -> None:
    bs, mx = cfg.bertscore, cfg.rerank.bertscore.max_tokens
    rev = model_rev(encoder, bs.layer, mx, mask_numbers=bs.mask_numbers, canonicalize=bs.canonicalize_aliases)
    items: list[tuple[str, str]] = []
    for i, r in enumerate(records):
        for key, raw in span_texts(r, cfg):
            p = prepare(raw, matcher, canonicalize_aliases=bs.canonicalize_aliases, mask_numbers=bs.mask_numbers)
            items.append((f"{i}\x1f{key}", p.text))
    for r in records:
        r.span_tokens, r.token_model_rev = [], rev
    for st in encode_texts(encoder, items, layer=bs.layer, max_tokens=mx, batch_size=batch_size):
        i, key = st.key.split("\x1f", 1)
        n, toks, blob = pack(st.emb)
        records[int(i)].span_tokens.append(SpanTokens(span_key=key, part=st.part, n_tokens=n, tokens_json=toks,
                                                      emb=blob))
