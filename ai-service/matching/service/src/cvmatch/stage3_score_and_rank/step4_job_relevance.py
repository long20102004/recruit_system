"""rel(job): muc lien quan cua mot cong viec trong CV voi JD, 0..1 (rr-4.0, plan F03).

    s(job)   = BERTScore F1( chuc danh JD , chuc danh cong viec )
    rel(job) = clip( (s - b) / (h - b) , 0 , 1 )      b, h = trung vi F1 cap chuc danh khac / cung nhom nghe
                                                      (`relevance.baseline_f1`, `full_f1`, train-dev v4)
    rel(job) = 0 voi khoa hoc / du an (chi job, intern)

Cong viec khong co ma tran token chuc danh (hoac BERTScore loi -> Model L): dung do gan nhom nghe KB
(`criteria_status._role_weight`, cung ham cong `experience_relevant` dang dung).
Dung chung cho relevant_experience, months_since_relevant, responsibility_in_role.
"""

from __future__ import annotations

from cvmatch.stage3_score_and_rank.step3_criterion_status import _WORK, _role_weight


def role_targets(title, relevant_criteria):
    groups = {g["group"] for g in (title.fields.get("target_groups", []) if title else [])}
    return groups or {g for c in relevant_criteria for g in c.fields.get("role_groups", [])}


def span_jobs(experiences):
    return {b.span_id: e for e in experiences for b in e.bullets if b.span_id}


def evidence_role_weight(experience, relevance, settings):
    if experience is None:
        return settings.rerank.b_role.other
    if experience.kind in _WORK:
        return relevance.get(experience.idx, 0.0)
    return settings.rerank.b_role.project


def job_relevance(experiences, bert_out, targets, role_rel, settings) -> dict[int, float]:
    b, h = settings.rerank.relevance.baseline_f1, settings.rerank.relevance.full_f1
    by_title = bert_out.job_title_f1 if bert_out is not None else {}
    out = {}
    for e in experiences:
        if e.kind not in _WORK:
            out[e.idx] = 0.0
        elif e.idx in by_title:
            out[e.idx] = min(1.0, max(0.0, (by_title[e.idx] - b) / (h - b)))
        else:
            out[e.idx] = _role_weight(e, targets, role_rel)
    return out


def dictionary_relevance(experiences, targets, role_rel) -> dict[int, float]:
    """Do gan nhom nghe KB (1,0 / 0,6 / 0) - dung cho Model L va cong."""
    return {e.idx: _role_weight(e, targets, role_rel) for e in experiences}
