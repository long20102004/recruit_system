"""Bước 8 của luồng JD: tính vector (cần model bge-m3).

- Một vector cho cả JD (từ `query_text_v2`), dùng ở nhánh semantic của bước tìm ứng viên.
- Vector từng token cho chức danh và các tiêu chí được chấm bằng BERTScore, lưu sẵn cho bước chấm điểm.
- Bỏ trách nhiệm gần như trùng nhau (BERTScore F1 giữa hai câu >= `criterion_dedup_f1`), giữ câu dài hơn.
- JD chưa có nhóm nghề -> đoán bằng độ giống vector với tâm nhóm.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from cvmatch.shared.settings import Settings
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.ai_models import Encoder
from cvmatch.shared.bertscore.stored_tokens import encode_token_matrices, token_matrix_version, pack_tokens
from cvmatch.stage1_prepare_documents.jd.jd_record import CriterionTokens, JdRecord
from cvmatch.shared.bertscore.prepare_text import prepare_for_bertscore
# loại tiêu chí được chấm bằng BERTScore (định nghĩa ở bước chấm điểm, dùng ở đây để biết tiêu chí nào cần vector)
from cvmatch.stage3_score_and_rank.step2_bertscore import SCORED_TYPES


def embed_jd_records(records: list[JdRecord], encoder: Encoder, settings: Settings,
                     matcher: SkillMatcher | None = None, roles=None) -> None:
    if not records:
        return
    role_fallback(records, encoder, settings, roles)
    dense = encoder.encode([r.query_text_v2 for r in records], max_tokens=settings.retrieve.semantic.max_tokens).dense
    embed_criterion_tokens(records, encoder, settings, matcher)
    for record, row in zip(records, dense):
        record.vectors = {"embed_model": encoder.key(), "dense": row.astype(np.float16)}


def _set_groups(record: JdRecord, groups: list[dict]) -> None:
    record.target_groups = groups
    for criterion in record.criteria:
        if criterion.type == "title_level":
            criterion.fields = {**criterion.fields, "target_groups": groups}


def role_fallback(records: list[JdRecord], encoder: Encoder, settings: Settings, roles=None) -> int:
    """JD chưa có nhóm nghề (bảng chức danh và từ khoá đều không ra):
    1. so vector chức danh JD với các chức danh mẫu gần nhất (cùng cách xếp nhóm của CV, role_classifier.py);
    2. vẫn không ra -> độ giống vector (chức danh + trách nhiệm) với tâm các nhóm; JD lai nhận thêm nhóm thứ hai nếu sát
       nhóm thứ nhất. Cập nhật cả tiêu chí `title_level`."""
    from cvmatch.shared.knowledge_base.role_group_by_embedding import experience_text, load_centroids

    assigned = 0
    todo = [r for r in records if not r.target_groups and r.raw_json.get("title")]
    if roles is not None and todo:
        for record, decision in zip(todo, roles.by_similar_titles([r.raw_json["title"] for r in todo], encoder)):
            if decision.group:
                _set_groups(record, [{"group": decision.group, "conf": decision.confidence}])
                assigned += 1
    centroids = load_centroids(settings, encoder.key())
    todo = [r for r in records if not r.target_groups] if centroids is not None else []
    if not todo:
        return assigned
    texts = [experience_text(r.raw_json.get("title"), [x.text_raw for x in r.responsibilities]) for r in todo]
    for record, similarity_row in zip(todo, centroids.scores(encoder.encode(texts, max_tokens=512).dense)):
        groups = [{"group": group, "conf": confidence} for group, confidence in centroids.top(similarity_row,
                                                                                               hybrid=True)]
        if groups:
            _set_groups(record, groups)
            assigned += 1
    return assigned


def _f1(a: np.ndarray, b: np.ndarray) -> float:
    """BERTScore F1 của hai câu từ ma trận vector token (đã chuẩn hoá độ dài 1).

    Recall = trung bình theo hàng của cosine lớn nhất (mỗi token của a giống token nào của b nhất);
    Precision = như vậy theo chiều ngược lại; F1 = trung bình điều hoà. Tính theo khối 512 hàng để đỡ tốn bộ nhớ.
    """
    if not len(a) or not len(b):
        return 0.0
    recall_sum = 0.0
    best_b = np.full(len(b), -1.0, dtype=np.float32)
    for start in range(0, len(a), 512):
        sim = (a[start:start + 512] @ b.T).clip(-1.0, 1.0)
        recall_sum += float(sim.max(axis=1).sum())
        np.maximum(best_b, sim.max(axis=0), out=best_b)
    recall, precision = recall_sum / len(a), float(best_b.mean())
    return 2 * precision * recall / (precision + recall) if min(precision, recall) > 0 else 0.0


def embed_criterion_tokens(records: list[JdRecord], encoder: Encoder, settings: Settings,
                           matcher: SkillMatcher | None) -> None:
    bertscore_settings, rerank_bertscore = settings.bertscore, settings.rerank.bertscore
    version = token_matrix_version(encoder, bertscore_settings.layer, rerank_bertscore.max_tokens,
                                   mask_numbers=bertscore_settings.mask_numbers,
                                   canonicalize=bertscore_settings.canonicalize_aliases)
    items = []
    for index, record in enumerate(records):
        for criterion in record.criteria:
            if criterion.type in ("title_level", *SCORED_TYPES):
                prepared = prepare_for_bertscore(criterion.text_raw, matcher,
                                                 canonicalize_aliases=bertscore_settings.canonicalize_aliases,
                                                 mask_numbers=bertscore_settings.mask_numbers)
                items.append((f"{index}\x1f{criterion.criterion_id}", prepared.text))
    parts_by_record = defaultdict(lambda: defaultdict(list))
    for part in encode_token_matrices(encoder, items, layer=bertscore_settings.layer,
                                      max_tokens=rerank_bertscore.max_tokens):
        index, key = part.key.split("\x1f", 1)
        parts_by_record[int(index)][key].append(part)
    results = []
    for index, record in enumerate(records):
        parts = parts_by_record[index]
        responsibilities = [c for c in record.criteria if c.type == "responsibility"]
        # Bỏ trách nhiệm gần trùng: xét câu dài trước, câu sau giống câu đã giữ quá ngưỡng thì bỏ
        kept, removed = [], set()
        for criterion in sorted(responsibilities, key=lambda c: -len(c.text_raw)):
            matrix = np.concatenate([p.emb.emb for p in parts[criterion.criterion_id]]).astype(np.float32)
            if any(_f1(matrix, other) >= rerank_bertscore.criterion_dedup_f1 for other in kept):
                removed.add(criterion.criterion_id)
            else:
                kept.append(matrix)
        criteria = [c for c in record.criteria if c.criterion_id not in removed]
        tokens = []
        for criterion in criteria:
            for part in parts.get(criterion.criterion_id, ()):
                n_tokens, tokens_json, blob = pack_tokens(part.emb)
                tokens.append(CriterionTokens(criterion_id=criterion.criterion_id, part=part.part, n_tokens=n_tokens,
                                              tokens_json=tokens_json, emb=blob))
        results.append((criteria, tokens))
    for record, (criteria, tokens) in zip(records, results):
        record.criteria, record.criterion_tokens, record.token_model_rev = criteria, tokens, version
