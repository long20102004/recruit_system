"""Bước 3.4a: mức liên quan (0..1) của từng công việc trong CV với JD, gọi tắt rel(công việc).

    chức danh: s = BERTScore F1(chức danh JD, chức danh công việc)
    nội dung:  s = trung bình trên các câu mô tả của công việc đó, của: F1 lớn nhất với một trách nhiệm của JD
    mỗi phần đổi về thang chung rồi kẹp trong [0, 1]: (s - b) / (h - b)
          b: giá trị điển hình khi KHÁC nhóm nghề -> 0;  h: giá trị điển hình khi CÙNG nhóm nghề -> 1
    rel = (1 - w) x phần chức danh + w x phần nội dung   (w = `content_weight`)
          kẹp từng phần TRƯỚC khi trộn: một phần quá cao / quá thấp không lấn hết phần kia
    rel = 0 với khoá học / dự án (chỉ tính việc làm và thực tập), trừ tin tuyển thực tập / fresher: dự án có ghi thời gian
          được tính, nhân `entry_project_weight`

Phần chức danh = (1 - g) x BERTScore + g x nhóm nghề KB (g = `title_group_weight`): cùng nghề nhưng viết khác chữ hoặc
khác tiếng ("Android Developer" và "Lập trình viên Flutter") thì BERTScore gần 0. Không rõ nhóm nghề -> chỉ BERTScore.

Chức danh chỉ có vài chữ nên dễ giống / khác nhầm ("kinh doanh phần mềm" và "phát triển phần mềm" chung nửa số chữ;
"QA Leader" và "Tester" không chung chữ nào); nội dung công việc bù lại phần đó.

Ví dụ: chức danh cho 0,53, nội dung cho 0,90, w = 0,5 -> rel = 0,72.
Thiếu mô tả công việc (hoặc JD không có trách nhiệm) -> chỉ dùng phần chức danh.

Công việc không có vector chức danh (hoặc BERTScore lỗi -> model L): dùng độ gần nhóm nghề của KB (1,0 / 0,6 / 0,
hàm `role_weight`, cũng là hàm của tiêu chí `experience_relevant`).
Dùng chung cho relevant_experience, months_since_relevant, responsibility_in_role.
"""

from __future__ import annotations

import numpy as np

from cvmatch.stage3_score_and_rank.step3_criterion_status import PROJECT_KINDS, WORK_KINDS, role_weight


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


def job_content_f1(experiences, bert_out, responsibility_ids) -> dict[int, float]:
    """Vị trí công việc -> trung bình trên các câu mô tả, của F1 lớn nhất giữa câu đó và một trách nhiệm của JD."""
    if bert_out is None or not bert_out.R.size:
        return {}
    wanted = set(responsibility_ids)
    rows = [i for i, criterion_id in enumerate(bert_out.crit_ids) if criterion_id in wanted]
    if not rows:
        return {}
    recall, precision = bert_out.R[rows], bert_out.P[rows]
    total = recall + precision
    best = np.where(total > 0, 2 * recall * precision / np.where(total > 0, total, 1.0), 0.0).max(axis=0)
    column = {span_id: j for j, span_id in enumerate(bert_out.span_ids)}
    out = {}
    for experience in experiences:
        columns = [column[b.span_id] for b in experience.bullets if b.span_id in column]
        if columns:
            out[experience.idx] = float(best[columns].mean())
    return out


def _to_unit(f1, baseline, full) -> float:
    """Đổi F1 về thang 0..1: `baseline` -> 0, `full` -> 1, ngoài khoảng thì kẹp."""
    return min(1.0, max(0.0, (f1 - baseline) / (full - baseline)))


def is_dated(experience) -> bool:
    """Mục có đủ ngày bắt đầu và ngày kết thúc (hoặc đang làm)."""
    period = experience.period
    return bool(period.start_ym and (period.end_ym or period.is_current))


def project_weight(experience, jd_level, settings) -> float:
    """Trọng số của một dự án khi tính kinh nghiệm: 0 trừ khi tin tuyển thực tập / fresher và dự án có ghi thời gian."""
    counted = _is_entry_project(experience, jd_level, settings) and is_dated(experience)
    return settings.rerank.relevance.entry_project_weight if counted else 0.0


def undated_project(experience, jd_level, settings) -> bool:
    """Dự án đáng lẽ được tính (tin thực tập / fresher) nhưng CV không ghi thời gian."""
    return _is_entry_project(experience, jd_level, settings) and not is_dated(experience)


def _is_entry_project(experience, jd_level, settings) -> bool:
    scale = settings.rerank.relevance
    return (scale.entry_project_weight > 0 and experience.kind in PROJECT_KINDS
            and jd_level is not None and jd_level <= scale.entry_level_max)


def job_relevance(experiences, bert_out, targets, role_rel, settings, jd_title=None,
                  responsibility_ids=(), jd_level=None) -> dict[int, float]:
    """Vị trí công việc -> rel (công thức ở đầu file). Không truyền `jd_level` thì không tính dự án."""
    closeness = job_closeness(experiences, bert_out, targets, role_rel, settings, jd_title, responsibility_ids)
    return {e.idx: closeness[e.idx] * (1.0 if e.kind in WORK_KINDS else project_weight(e, jd_level, settings))
            for e in experiences}


def job_closeness(experiences, bert_out, targets, role_rel, settings, jd_title=None,
                  responsibility_ids=()) -> dict[int, float]:
    """Như `job_relevance` nhưng chưa nhân trọng số: dự án cũng có mức liên quan, dù ghi ngày hay không."""
    scale = settings.rerank.relevance
    content_f1 = job_content_f1(experiences, bert_out, responsibility_ids) if scale.content_weight > 0 else {}
    title_f1 = bert_out.job_title_f1 if bert_out is not None else {}
    relevance = {}
    for experience in experiences:
        content = _to_unit(content_f1[experience.idx], scale.content_baseline_f1, scale.content_full_f1) \
            if experience.idx in content_f1 else None
        group = None
        if targets and (experience.role_group or experience.title_role_groups):
            group = role_weight(experience, targets, role_rel, jd_title, any_kind=True)
        if experience.kind not in WORK_KINDS:
            # Tên dự án không phải chức danh nên không so chữ: chỉ dùng nhóm nghề và nội dung
            parts = [x for x in (group, content) if x is not None]
            relevance[experience.idx] = sum(parts) / len(parts) if parts else 0.0
        elif experience.idx in title_f1:
            value = _to_unit(title_f1[experience.idx], scale.baseline_f1, scale.full_f1)
            if group is not None:
                value = (1 - scale.title_group_weight) * value + scale.title_group_weight * group
            if content is not None:
                value = (1 - scale.content_weight) * value + scale.content_weight * content
            relevance[experience.idx] = value
        elif group is not None or content is None:
            relevance[experience.idx] = role_weight(experience, targets, role_rel, jd_title)
        else:
            # Không có chức danh, chưa rõ nghề: chỉ còn nội dung công việc, nên không vượt mức của nghề kề
            relevance[experience.idx] = content * role_rel.adjacent
    return relevance


def dictionary_relevance(experiences, targets, role_rel, jd_title=None) -> dict[int, float]:
    """Độ gần nhóm nghề theo KB (1,0 / 0,6 / 0), dùng cho model L và cổng yêu cầu bắt buộc."""
    return {e.idx: role_weight(e, targets, role_rel, jd_title) for e in experiences}
