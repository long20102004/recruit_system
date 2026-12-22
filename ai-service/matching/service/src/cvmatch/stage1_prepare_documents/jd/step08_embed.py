"""B7 (phan vector). Embedding van ban truy van va tung trach nhiem cua JD, theo LO (thiet ke 05 B7)."""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from cvmatch.shared.settings import Settings
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.ai_models import Encoder
from cvmatch.shared.bertscore.stored_tokens import encode_token_matrices, token_matrix_version, pack_tokens
from cvmatch.stage1_prepare_documents.jd.jd_record import CriterionTokens, JdRecord
from cvmatch.shared.bertscore.prepare_text import prepare_for_bertscore
from cvmatch.stage3_score_and_rank.step2_bertscore import SCORED_TYPES


def embed_jd_records(records: list[JdRecord], encoder: Encoder, settings: Settings,
                     matcher: SkillMatcher | None = None) -> None:
    if not records:
        return
    role_fallback(records, encoder, settings)
    dense = encoder.encode([r.query_text_v2 for r in records], max_tokens=settings.retrieve.semantic.max_tokens).dense
    embed_criterion_tokens(records, encoder, settings, matcher)
    for record, row in zip(records, dense):
        record.vectors = {"embed_model": encoder.key(), "dense": row.astype(np.float16)}


def role_fallback(records: list[JdRecord], encoder: Encoder, settings: Settings) -> int:
    """M12 D-2 buoc 5: JD khong co nhom dich (alias + tu khoa truot) -> cosine bge-m3 (chuc danh + trach nhiem) voi
    tam nhom nghe; JD lai nhan them nhom nhi trong `second_margin`. Cap nhat ca tieu chi `title_level`."""
    from cvmatch.shared.knowledge_base.role_group_by_embedding import experience_text, load_centroids

    cents = load_centroids(settings, encoder.key())
    todo = [r for r in records if not r.target_groups] if cents is not None else []
    if not todo:
        return 0
    texts = [experience_text(r.raw_json.get("title"), [x.text_raw for x in r.responsibilities]) for r in todo]
    n = 0
    for record, row in zip(todo, cents.scores(encoder.encode(texts, max_tokens=512).dense)):
        groups = [{"group": g, "conf": c} for g, c in cents.top(row, hybrid=True)]
        if groups:
            record.target_groups = groups
            for c in record.criteria:
                if c.type == "title_level":
                    c.fields = {**c.fields, "target_groups": groups}
            n += 1
    return n


def _f1(a: np.ndarray, b: np.ndarray) -> float:
    """BERTScore tren token da chuan L2, khong IDF va khong rescale."""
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
    bertscore_settings, v2 = settings.bertscore, settings.rerank.bertscore
    rev = token_matrix_version(encoder, bertscore_settings.layer, v2.max_tokens, mask_numbers=bertscore_settings.mask_numbers,
                    canonicalize=bertscore_settings.canonicalize_aliases)
    items = []
    for i, record in enumerate(records):
        for c in record.criteria:
            if c.type in ("title_level", *SCORED_TYPES):
                p = prepare_for_bertscore(c.text_raw, matcher, canonicalize_aliases=bertscore_settings.canonicalize_aliases,
                            mask_numbers=bertscore_settings.mask_numbers)
                items.append((f"{i}\x1f{c.criterion_id}", p.text))
    by_record = defaultdict(lambda: defaultdict(list))
    for part in encode_token_matrices(encoder, items, layer=bertscore_settings.layer, max_tokens=v2.max_tokens):
        i, key = part.key.split("\x1f", 1)
        by_record[int(i)][key].append(part)
    results = []
    for i, record in enumerate(records):
        parts = by_record[i]
        responsibilities = [c for c in record.criteria if c.type == "responsibility"]
        kept, removed = [], set()
        for c in sorted(responsibilities, key=lambda c: -len(c.text_raw)):
            mat = np.concatenate([p.emb.emb for p in parts[c.criterion_id]]).astype(np.float32)
            if any(_f1(mat, other) >= v2.criterion_dedup_f1 for other in kept):
                removed.add(c.criterion_id)
            else:
                kept.append(mat)
        criteria = [c for c in record.criteria if c.criterion_id not in removed]
        tokens = []
        for c in criteria:
            for part in parts.get(c.criterion_id, ()):
                n, toks, blob = pack_tokens(part.emb)
                tokens.append(CriterionTokens(criterion_id=c.criterion_id, part=part.part, n_tokens=n,
                                              tokens_json=toks, emb=blob))
        results.append((criteria, tokens))
    for record, (criteria, tokens) in zip(records, results):
        record.criteria, record.criterion_tokens, record.token_model_rev = criteria, tokens, rev
