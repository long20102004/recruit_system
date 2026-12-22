"""Bước 4: lời giải thích cho ỨNG VIÊN: không hiện điểm hay số liệu của model, chỉ nói CV đã thể hiện / chưa thể hiện
điều gì và gợi ý bổ sung.

Thêm hai mục riêng:
- off_topic: câu CV không liên quan tới JD (Precision BERTScore thấp hơn tau_lo với mọi tiêu chí);
- other_role: trách nhiệm đạt nhưng bằng chứng nằm ở công việc khác nghề (gợi ý ứng viên làm rõ).
"""

from cvmatch.stage4_explain.build_explanation import criterion_rows, legacy_sections, render
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus
from cvmatch.stage3_score_and_rank.step2_bertscore import CvScores
from cvmatch.stage3_score_and_rank.step4_job_relevance import evidence_role_weight
from cvmatch.stage3_score_and_rank.step3_responsibility_status import SpanMeta

# số liệu được giữ lại cho ứng viên (dữ kiện đọc từ CV, không phải điểm của model)
_CANDIDATE_VALUE_KEYS = {"studying", "expected_end_ym", "role_group", "kind", "title"}


def build_candidate_analysis(criteria: list[Criterion], statuses: dict[str, CriterionStatus],
                             spans: dict[str, SpanMeta], *, settings, scores: CvScores | None = None,
                             jd_tokens=None, cv_tokens=None,
                             matcher=None, degraded=False, band=None, jobs=None, relevance=None) -> dict:
    """Payload lời giải thích cho ứng viên."""
    rows = criterion_rows(settings, criteria, statuses, spans, scores=scores, jd_tokens=jd_tokens, cv_tokens=cv_tokens,
                          matcher=matcher, degraded=degraded)
    thresholds = settings.rerank.bertscore.thresholds
    for row in rows:
        # ứng viên không thấy số liệu của model; chỉ giữ dữ kiện đọc từ CV để viết ghi chú (đang học, nhóm nghề)
        row["value"] = {k: v for k, v in row["value"].items() if k in _CANDIDATE_VALUE_KEYS}
    off_topic, other_role = [], []
    if not degraded and scores is not None and scores.P.size:
        off_topic = [{"span_id": sid, "quote": spans[sid].text_raw}
                     for sid, precision in zip(scores.span_ids, scores.P.max(axis=0))
                     if precision < thresholds.tau_lo and sid in spans]
    if jobs and relevance is not None:
        for row in rows:
            if row["type"] != "responsibility" or row["status"] not in {"met", "partial"}:
                continue
            job = jobs.get(row["span_id"])
            if job is not None and evidence_role_weight(job, relevance, settings) < 0.5:
                other_role.append({"criterion_id": row["criterion_id"], "text": row["text"],
                                   "span_id": row["span_id"], "quote": row["quote"], "job_title": job.title_raw})
    sections = dict(
        legacy_sections(rows),
        met=[r for r in rows if r["status"] == "met"],
        missing=[r for r in rows if r["required"] and r["status"] == "unknown"
                 and r["type"] != "title_level"],
        uncovered=[r for r in rows if r["status"] == "partial" and r["uncovered_jd_terms"]],
        off_topic=off_topic, other_role=other_role)
    if band is not None:
        sections["band_label"] = getattr(settings.explain.band_labels, band)
    return render(settings, audience="candidate", sections=sections, rows=rows,
                  contributions={"pos": [], "neg": []}, spans=spans, matcher=matcher)
