"""Bước 3.4a: mức liên quan (0..1) của từng công việc trong CV với JD, gọi tắt rel(công việc).

    s   = BERTScore F1(chức danh JD, chức danh công việc)
    rel = (s - b) / (h - b), kẹp trong [0, 1]
          b = 0,6672: F1 điển hình của hai chức danh KHÁC nhóm nghề -> rel 0
          h = 0,7290: F1 điển hình của hai chức danh CÙNG nhóm nghề -> rel 1
    rel = 0 với khoá học / dự án (chỉ tính việc làm và thực tập)

Ví dụ: JD "Backend Developer", công việc "Java Software Engineer", F1 = 0,70 -> rel = (0,70 - 0,6672) / 0,0618 = 0,53.

Công việc không có vector chức danh (hoặc BERTScore lỗi -> model L): dùng độ gần nhóm nghề của KB (1,0 / 0,6 / 0,
hàm `role_weight`, cũng là hàm của tiêu chí `experience_relevant`).
Dùng chung cho relevant_experience, months_since_relevant, responsibility_in_role.
"""

from __future__ import annotations

from cvmatch.stage3_score_and_rank.step3_criterion_status import WORK_KINDS, role_weight


def role_targets(title, relevant_criteria):
    """Nhóm nghề JD tuyển: lấy từ tiêu chí chức danh; không có thì từ các tiêu chí "số năm đúng nghề"."""
    groups = {g["group"] for g in (title.fields.get("target_groups", []) if title else [])}
    return groups or {g for c in relevant_criteria for g in c.fields.get("role_groups", [])}


def span_jobs(experiences):
    """Mã câu -> công việc / dự án chứa câu đó."""
    return {b.span_id: e for e in experiences for b in e.bullets if b.span_id}


def evidence_role_weight(experience, relevance, settings):
    """Trọng số của một câu bằng chứng theo nơi nó nằm: trong công việc -> rel của công việc; trong dự án -> 0,6;
    nơi khác -> 0,5."""
    if experience is None:
        return settings.rerank.b_role.other
    if experience.kind in WORK_KINDS:
        return relevance.get(experience.idx, 0.0)
    return settings.rerank.b_role.project


def job_relevance(experiences, bert_out, targets, role_rel, settings, jd_title=None) -> dict[int, float]:
    """Vị trí công việc -> rel (công thức ở đầu file)."""
    baseline, full = settings.rerank.relevance.baseline_f1, settings.rerank.relevance.full_f1
    title_f1 = bert_out.job_title_f1 if bert_out is not None else {}
    relevance = {}
    for experience in experiences:
        if experience.kind not in WORK_KINDS:
            relevance[experience.idx] = 0.0
        elif experience.idx in title_f1:
            relevance[experience.idx] = min(1.0, max(0.0, (title_f1[experience.idx] - baseline) / (full - baseline)))
        else:
            relevance[experience.idx] = role_weight(experience, targets, role_rel, jd_title)
    return relevance


def dictionary_relevance(experiences, targets, role_rel, jd_title=None) -> dict[int, float]:
    """Độ gần nhóm nghề theo KB (1,0 / 0,6 / 0), dùng cho model L và cổng yêu cầu bắt buộc."""
    return {e.idx: role_weight(e, targets, role_rel, jd_title) for e in experiences}
