"""Bước 4: lời giải thích cho ỨNG VIÊN: không hiện điểm hay số liệu của model, chỉ nói CV đã thể hiện / chưa thể hiện
điều gì và nên bổ sung gì.

Các mục trong lời giải thích, theo thứ tự ứng viên cần biết:
    blocked        yêu cầu bắt buộc chưa đạt khiến hồ sơ bị xếp sau, kèm số tháng tính được từ CV
    shown          yêu cầu CV đã thể hiện, mỗi yêu cầu một câu trích
    nearest        phần việc của tin kèm câu CV gần nhất; không kết luận đáp ứng hay chưa, người đọc tự đối chiếu
    listed_skills  kỹ năng mới được liệt kê, chưa thấy dùng trong công việc -> nên thêm ví dụ
    unclear        yêu cầu chưa kết luận được vì CV thiếu thông tin (không ghi ngày...)
    absent_skills, absent_preferred   kỹ năng CV chưa nhắc tới
    absent_tasks   phần việc chưa tìm thấy câu nào đủ gần
    other_role     câu khớp nhưng nằm ở công việc khác nghề (gợi ý ứng viên làm rõ)
    off_topic      câu CV không liên quan tới tin (Precision BERTScore thấp hơn tau_lo với mọi tiêu chí) và không là bằng
                   chứng của dòng nào

`met`, `missing`, `uncovered` là danh sách đầy đủ, giữ cho nơi đọc dữ liệu có cấu trúc; phần chữ dùng các mục trên.
"""

from cvmatch.stage4_explain.build_explanation import criterion_rows, legacy_sections, render
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus, gate_detail
from cvmatch.stage3_score_and_rank.step2_bertscore import CvScores
from cvmatch.stage3_score_and_rank.step3_criterion_status import WORK_KINDS
from cvmatch.stage3_score_and_rank.step4_job_relevance import evidence_role_weight
from cvmatch.stage3_score_and_rank.step3_responsibility_status import SpanMeta

# số liệu được giữ lại cho ứng viên (dữ kiện đọc từ CV và tin tuyển, không phải điểm của model)
_CANDIDATE_VALUE_KEYS = {"studying", "expected_end_ym", "role_group", "kind", "title", "months", "threshold",
                         "has_undated", "has_unclassified", "duration_unstated", "source", "via", "missing_skill",
                         "projects", "n_projects", "has_adjacent", "major_unclear", "level_unstated"}
_DURATIONS = {"experience_total", "experience_relevant", "skill_duration", "context_duration"}
# mục chỉ mẫu chữ cần, trùng với `met` / `missing` / `criteria` nên không trả ra ngoài
_TEXT_ONLY = ("shown", "nearest", "unclear", "absent_tasks", "durations", "max_extra")
_MAX_LINES = 6           # số dòng tối đa của mục "chưa tìm thấy câu gần"
_CLOSENESS = {"met": 0, "partial": 1, "unknown": 2, "not_met": 3}      # thứ tự hiện: câu gần hơn lên trước
_MAX_EXTRA = 3           # số dòng tối đa của hai mục gợi ý cuối


def _skill_names(rows, status, *, required=None):
    """Tên kỹ năng theo trạng thái; kỹ năng suy từ kỹ năng con thì ghi kèm: SQL (SQL Server)."""
    return [f'{r["text"]} ({r["value"]["via"]})' if r["value"].get("via") else r["text"] for r in rows
            if r["type"] == "skill_group" and r["status"] == status and required in (None, r["required"])]


def _readable_sections(rows, blocked_ids):
    """Các mục của phần chữ. Dòng chức danh bỏ qua: "Business Analyst: đã đáp ứng" không giúp gì cho ứng viên."""
    others = [r for r in rows if r["type"] not in ("skill_group", "title_level")]
    unclear = [r for r in others if r["status"] in ("partial", "unknown", "not_met") and r["required"]
               and r["type"] != "responsibility" and r["criterion_id"] not in blocked_ids]
    tasks = [r for r in others if r["type"] == "responsibility"]
    return dict(
        blocked=[r for r in rows if r["criterion_id"] in blocked_ids],
        shown=[r for r in others if r["status"] == "met" and r["type"] != "responsibility"],
        nearest=sorted((r for r in tasks if r["evidence"]), key=lambda r: _CLOSENESS[r["status"]]),
        shown_skills=_skill_names(rows, "met"),
        listed_skills=_skill_names(rows, "partial"),
        unclear=unclear,
        absent_skills=_skill_names(rows, "unknown", required=True) + _skill_names(rows, "not_met", required=True),
        absent_preferred=_skill_names(rows, "unknown", required=False),
        # dòng xoay quanh một kỹ năng đã nêu ở absent_skills thì không nhắc lại
        absent_tasks=[r for r in tasks if not r["evidence"] and r["required"]
                      and not r["value"].get("missing_skill")][:_MAX_LINES])


def build_candidate_analysis(criteria: list[Criterion], statuses: dict[str, CriterionStatus],
                             spans: dict[str, SpanMeta], *, settings, scores: CvScores | None = None,
                             jd_tokens=None, cv_tokens=None, cap_applied=False,
                             matcher=None, degraded=False, band=None, jobs=None, relevance=None) -> dict:
    """Payload lời giải thích cho ứng viên. `cap_applied`: hồ sơ bị cổng yêu cầu bắt buộc xếp sau."""
    rows = criterion_rows(settings, criteria, statuses, spans, scores=scores, jd_tokens=jd_tokens, cv_tokens=cv_tokens,
                          matcher=matcher, degraded=degraded)
    thresholds = settings.rerank.bertscore.thresholds
    for row in rows:
        row["value"] = {k: v for k, v in row["value"].items() if k in _CANDIDATE_VALUE_KEYS}
    off_topic, other_role = [], []
    if not degraded and scores is not None and scores.P.size:
        cited = {ev["span_id"] for row in rows for ev in row["evidence"]}
        off_topic = [{"span_id": sid, "quote": spans[sid].text_raw}
                     for sid, precision in zip(scores.span_ids, scores.P.max(axis=0))
                     if precision < thresholds.tau_lo and sid in spans and sid not in cited]
    if jobs and relevance is not None:
        for row in rows:
            if row["type"] != "responsibility" or row["status"] != "met":
                continue
            job = jobs.get(row["span_id"])
            # chỉ kết luận "khác nghề" với việc làm đã rõ nghề
            if job is not None and job.kind in WORK_KINDS and job.role_group \
                    and evidence_role_weight(job, relevance, settings) < 0.5:
                other_role.append({"criterion_id": row["criterion_id"], "text": row["text"],
                                   "span_id": row["span_id"], "quote": row["quote"], "job_title": job.title_raw})
    # Người làm đúng nghề đủ số năm tin cần: chức danh viết khác kiểu không phải là "khác nghề"
    if any(r["type"] == "experience_relevant" and r["status"] == "met" for r in rows):
        other_role = []
    blocked_ids = set(gate_detail(criteria, statuses, settings.rerank.gate)[0]) if cap_applied else set()
    sections = dict(
        legacy_sections(rows),
        met=[r for r in rows if r["status"] == "met"],
        missing=[r for r in rows if r["required"] and r["status"] == "unknown"
                 and r["type"] != "title_level"],
        uncovered=[r for r in rows if r["status"] == "partial" and r["uncovered_jd_terms"]],
        off_topic=off_topic, other_role=other_role, max_extra=_MAX_EXTRA, durations=sorted(_DURATIONS),
        **_readable_sections(rows, blocked_ids))
    if band is not None:
        sections["band_label"] = getattr(settings.explain.band_labels, band)
    out = render(settings, audience="candidate", sections=sections, rows=rows,
                 contributions={"pos": [], "neg": []}, spans=spans, matcher=matcher)
    for key in _TEXT_ONLY:
        out["sections"].pop(key, None)
    return out
