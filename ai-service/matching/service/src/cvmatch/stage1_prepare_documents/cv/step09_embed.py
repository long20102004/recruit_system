"""Bước 9 của luồng CV: tính vector (cần model bge-m3), chạy theo lô để tận dụng GPU.

Tạo hai loại:
- một vector cho cả CV (từ `embed_text` của bước 8), dùng ở nhánh semantic của bước tìm ứng viên;
- vector từng token cho mỗi câu kinh nghiệm / dự án và chức danh, lưu sẵn để bước chấm điểm tính BERTScore.
"""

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
    if context is not None:   # đoán nhóm nghề bằng vector cho mục chưa có nhóm, trước khi lưu role_fit
        from cvmatch.stage1_prepare_documents.cv.step08_annotate_for_matching import role_fallback

        role_fallback(records, encoder, context)
    docs = encoder.encode([r.embed_text or "" for r in records], batch_size,
                          max_tokens=settings.retrieve.semantic.max_tokens)
    for record, dense in zip(records, docs.dense):
        record.vectors = {"embed_model": encoder.key(), "doc_dense": dense.astype(np.float16)}
    embed_span_tokens(records, encoder, settings, matcher, batch_size)


def span_texts(record: CvRecord, settings: Settings) -> list[tuple[str, str]]:
    """Các (mã câu, chữ gốc) cần vector token: gạch đầu dòng trong `span_scope` + chức danh từng công việc.

    Vd [("E0-b0", "Xây dựng REST API..."), ("title:E0", "Backend Developer")].
    """
    scope = set(settings.rerank.bertscore.span_scope)
    texts = [(b.span_id, b.text_raw) for b in record.bullets if b.section in scope and b.span_id]
    texts += [(f"title:E{e.idx}", e.title_raw) for e in record.experiences
              if e.section == "experience" and e.title_raw and e.title_raw.strip()]
    return texts


def embed_span_tokens(records: list[CvRecord], encoder: Encoder, settings: Settings, matcher: SkillMatcher | None,
                      batch_size: int | None = None) -> None:
    """Tính vector token cho mọi câu của cả lô CV trong một lần gọi model."""
    bertscore_settings, max_tokens = settings.bertscore, settings.rerank.bertscore.max_tokens
    version = token_matrix_version(encoder, bertscore_settings.layer, max_tokens,
                                   mask_numbers=bertscore_settings.mask_numbers,
                                   canonicalize=bertscore_settings.canonicalize_aliases)
    items: list[tuple[str, str]] = []
    for index, record in enumerate(records):
        for key, raw in span_texts(record, settings):
            prepared = prepare_for_bertscore(raw, matcher, canonicalize_aliases=bertscore_settings.canonicalize_aliases,
                                             mask_numbers=bertscore_settings.mask_numbers)
            # khoá ghép "vị trí CV trong lô" + ký tự phân cách \x1f + "mã câu", để sau tách ra trả về đúng CV
            items.append((f"{index}\x1f{key}", prepared.text))
    for record in records:
        record.span_tokens, record.token_model_rev = [], version
    for stored in encode_token_matrices(encoder, items, layer=bertscore_settings.layer, max_tokens=max_tokens,
                                        batch_size=batch_size):
        index, key = stored.key.split("\x1f", 1)
        n_tokens, tokens_json, blob = pack_tokens(stored.emb)
        records[int(index)].span_tokens.append(SpanTokens(span_key=key, part=stored.part, n_tokens=n_tokens,
                                                          tokens_json=tokens_json, emb=blob))
