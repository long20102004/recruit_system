"""Bước 4: lời giải thích cho HR: điểm, nhóm, lý do bị chặn, lý do tăng / giảm điểm, và từng tiêu chí."""

from cvmatch.stage4_explain.build_explanation import criterion_rows, legacy_sections, render
from cvmatch.stage4_explain.reasons import build_reasons
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus, gate_detail
from cvmatch.stage3_score_and_rank.step2_bertscore import SCORED_TYPES
from cvmatch.stage3_score_and_rank.step5_ranker_model import Contributions
from cvmatch.stage3_score_and_rank.step3_responsibility_status import SpanMeta
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES

# feature liên quan chức danh / thời gian: giải thích bằng tiêu chí chức danh hoặc tiêu chí số năm
_TIME = {"title_match", "level_fit", "relevant_experience", "months_since_relevant", "relevant_experience_kb",
         "months_since_relevant_kb"}


def _sources(feature, rows):
    """Các tiêu chí JD tạo nên một feature (để nói feature đó tốt / kém nhờ tiêu chí nào)."""
    if feature in {"core_tech_evidence", "required_skill_coverage", "required_skill_depth", "preferred_skill_coverage"}:
        preferred = feature == "preferred_skill_coverage"
        return [r for r in rows if r["type"] == "skill_group" and r["required"] != preferred]
    if feature in {"responsibility_coverage", "responsibility_in_role"}:
        return [r for r in rows if r["type"] == "responsibility"]
    if feature == "criteria_coverage":
        return [r for r in rows if r["type"] in SCORED_TYPES]
    if feature == "domain_match":
        return [r for r in rows if r["type"] == "domain"]
    if feature in _TIME:
        titles = [r for r in rows if r["type"] == "title_level"]
        return titles or [r for r in rows if r["type"] in {"experience_relevant", "experience_total"}]
    return []


def _blocked_by(criteria, statuses, settings):
    """Chữ gốc của các yêu cầu bắt buộc khiến CV bị xếp sau (cùng luật với cổng ở bước 3.6)."""
    blocked = set(gate_detail(criteria, statuses, settings.rerank.gate)[0])
    return [c.text_raw for c in criteria if c.criterion_id in blocked]


def build_hr_explanation(criteria: list[Criterion], statuses: dict[str, CriterionStatus],
                         spans: dict[str, SpanMeta], *, settings, contrib_top: Contributions | None = None,
                         scores=None, jd_tokens=None,
                         cv_tokens=None, matcher=None, score=None, band=None, cap_applied=False, features=None,
                         degraded=False, jobs=None, relevance=None) -> dict:
    """Payload lời giải thích cho HR."""
    rows = criterion_rows(settings, criteria, statuses, spans, scores=scores, jd_tokens=jd_tokens, cv_tokens=cv_tokens,
                          matcher=matcher, degraded=degraded, hr=True, jobs=jobs, relevance=relevance)
    contributions = {"pos": [], "neg": []}
    if contrib_top is not None:
        for sign in contributions:
            for feature in getattr(contrib_top, sign)[:3]:
                if feature not in ALL_FEATURES:
                    continue
                sources = _sources(feature, rows)
                contributions[sign].append({"feature": feature,
                                            "criterion_ids": [r["criterion_id"] for r in sources]})
    a1 = (features or {}).get("required_skill_coverage")       # % kỹ năng bắt buộc, hiện trong lời giải thích
    sections = dict(legacy_sections(rows, hr=True), score=score, scale=100, band=band, cap_applied=cap_applied,
                    band_label=getattr(settings.explain.band_labels, band) if band else None,
                    a1_pct=round(100 * a1) if a1 is not None else None,
                    reasons=build_reasons(contrib_top, features, rows),
                    blocked_by=_blocked_by(criteria, statuses, settings) if cap_applied else [])
    return render(settings, audience="hr", sections=sections, rows=rows, contributions=contributions,
                  spans=spans, matcher=matcher)
