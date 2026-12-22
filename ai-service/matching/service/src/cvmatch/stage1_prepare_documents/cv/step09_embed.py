"""Tao vector tai lieu va ma tran token cho tung span CV."""

from __future__ import annotations

import numpy as np

from cvmatch.shared.settings import Settings
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.ai_models import Encoder
from cvmatch.shared.bertscore.stored_tokens import encode_token_matrices, token_matrix_version, pack_tokens
from cvmatch.stage1_prepare_documents.cv.cv_record import CvRecord, SpanTokens
from cvmatch.shared.bertscore.prepare_text import prepare_for_bertscore


def embed_records(records: list[CvRecord], encoder: Encoder, batch_size: int | None = None, *,
                  settings: Settings, matcher: SkillMatcher | None = None, context=None) -> None:
    if not records:
        return
    if context is not None:   # M12 D-2: gan nhom nghe du phong bang bge-m3 truoc khi ghi cv_role_fit
        from cvmatch.stage1_prepare_documents.cv.step08_annotate_for_matching import role_fallback

        role_fallback(records, encoder, context)
    docs = encoder.encode([r.embed_text or "" for r in records], batch_size,
                          max_tokens=settings.retrieve.semantic.max_tokens)
    for record, dense in zip(records, docs.dense):
        record.vectors = {"embed_model": encoder.key(), "doc_dense": dense.astype(np.float16)}
    embed_span_tokens(records, encoder, settings, matcher, batch_size)


def span_texts(record: CvRecord, settings: Settings) -> list[tuple[str, str]]:
    """(span_key, text_raw) can ma tran token: gach trong `span_scope` + chuc danh tung muc kinh nghiem."""
    scope = set(settings.rerank.bertscore.span_scope)
    out = [(b.span_id, b.text_raw) for b in record.bullets if b.section in scope and b.span_id]
    out += [(f"title:E{e.idx}", e.title_raw) for e in record.experiences
            if e.section == "experience" and e.title_raw and e.title_raw.strip()]
    return out


def embed_span_tokens(records: list[CvRecord], encoder: Encoder, settings: Settings, matcher: SkillMatcher | None,
                      batch_size: int | None = None) -> None:
    bertscore_settings, mx = settings.bertscore, settings.rerank.bertscore.max_tokens
    rev = token_matrix_version(encoder, bertscore_settings.layer, mx, mask_numbers=bertscore_settings.mask_numbers, canonicalize=bertscore_settings.canonicalize_aliases)
    items: list[tuple[str, str]] = []
    for i, r in enumerate(records):
        for key, raw in span_texts(r, settings):
            p = prepare_for_bertscore(raw, matcher, canonicalize_aliases=bertscore_settings.canonicalize_aliases, mask_numbers=bertscore_settings.mask_numbers)
            items.append((f"{i}\x1f{key}", p.text))
    for r in records:
        r.span_tokens, r.token_model_rev = [], rev
    for st in encode_token_matrices(encoder, items, layer=bertscore_settings.layer, max_tokens=mx, batch_size=batch_size):
        i, key = st.key.split("\x1f", 1)
        n, toks, blob = pack_tokens(st.emb)
        records[int(i)].span_tokens.append(SpanTokens(span_key=key, part=st.part, n_tokens=n, tokens_json=toks,
                                                      emb=blob))
