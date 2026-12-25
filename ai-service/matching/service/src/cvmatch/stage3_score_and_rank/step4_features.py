"""Bước 3.4b: tính các feature (con số đầu vào của model xếp hạng) cho MỘT cặp JD - CV, độc lập với các cặp khác.

So chữ bằng BERTScore:
    title_match              F1 lớn nhất giữa chức danh JD và chức danh 3 công việc gần nhất
    responsibility_coverage  trung bình có trọng số (bắt buộc 1,0, ưu tiên 0,5) của R câu bằng chứng tốt nhất của mỗi
                             trách nhiệm. Vd 3 trách nhiệm bắt buộc có R = 0,8; 0,7; 0,6 -> 0,70
    responsibility_in_role   như trên, nhân thêm trọng số nơi chứa câu bằng chứng (rel của công việc / 0,6 dự án /
                             0,5 nơi khác): bằng chứng nằm trong công việc đúng nghề có giá trị hơn
    criteria_coverage        trung bình R tốt nhất trên mọi tiêu chí được so (trách nhiệm, câu kỹ năng, miền)
    domain_match             R lớn nhất của tiêu chí miền nghiệp vụ (chỉ để giải thích, không vào model)
    relevant_experience      tổng rel(công việc) của 60 tháng đúng nghề nhất / 60   (lưới tháng, không cộng trùng)
    months_since_relevant    số tháng từ lần cuối làm công việc có rel >= 0,5 (0 = đang làm, 120 = chưa từng)
Dữ kiện có cấu trúc:
    required_skill_coverage  trung bình mức bằng chứng của các nhóm kỹ năng bắt buộc: dùng trong công việc 1,0 ·
                             trong dự án hoặc kỹ năng con trong công việc 0,8 · chỉ liệt kê 0,5 · không có 0
    preferred_skill_coverage như trên cho nhóm kỹ năng ưu tiên
    core_tech_evidence       mức bằng chứng của công nghệ chủ đạo (nhắc nhiều nhất trong JD, chức danh tính 3 lần)
    required_skill_depth     trung bình min(tháng dùng nhóm bắt buộc, 36) / 36; tháng trong 36 tháng gần nhất tính đủ,
                             cũ hơn tính một nửa
    level_fit                độ khớp cấp bậc; JD không ghi cấp -> suy từ số năm yêu cầu hoặc từ khoá "thực tập"
    relevant_experience_kb   như relevant_experience / months_since_relevant nhưng rel theo nhóm nghề KB (model L)
    months_since_relevant_kb
    document_similarity      cosine giữa vector cả CV và vector cả JD

Feature không tính được thì để None kèm lý do (`missing_reason`): not_applicable (JD không có tiêu chí liên quan),
insufficient (CV thiếu dữ liệu), error (BERTScore lỗi). LightGBM tự xử lý giá trị thiếu.
"""

import re
from collections import Counter
from dataclasses import dataclass
from statistics import mean
from typing import Literal

from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics
from cvmatch.shared.work_timeline import months_since, weighted_months
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus
from cvmatch.stage3_score_and_rank.step2_bertscore import SCORED_TYPES, CvScores
from cvmatch.stage3_score_and_rank.step3_criterion_status import WORK_KINDS
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import CvFacts
from cvmatch.stage3_score_and_rank.step4_job_relevance import (
    dictionary_relevance, evidence_role_weight, job_closeness, job_relevance, project_weight, role_targets, span_jobs,
    undated_project,
)
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES

MissingReason = Literal["not_applicable", "insufficient", "error"]
MONTH_FEATURES = frozenset(("months_since_relevant", "months_since_relevant_kb"))
# Mức bằng chứng kỹ năng dùng trong feature: dùng trong công việc / trong dự án / chỉ liệt kê
LEVEL_WORK, LEVEL_PROJECT, LEVEL_LISTED = 1.0, 0.8, 0.5


@dataclass(frozen=True)
class FeatureRow:
    values: dict[str, float | None]
    missing_reason: dict[str, MissingReason]


def _mean(values):
    """Trung bình; danh sách rỗng hoặc có giá trị thiếu -> None."""
    return None if not values or None in values else mean(values)


def _unit(value):
    """Kẹp vào [0, 1]."""
    return min(1.0, max(0.0, float(value)))


# --------------------------------------------------------------------------------------------- kỹ năng

def _option_level(option, cv: CvFacts, skill_rel) -> float:
    """Mức bằng chứng tốt nhất của CV cho một lựa chọn kỹ năng."""
    concept, raw = option.get("concept_id"), option.get("raw_term")
    if raw and not concept:
        level = cv.raw_skill_levels.get(raw, 0.0)
        return LEVEL_WORK if level >= 1.0 else LEVEL_LISTED if level > 0 else 0.0
    best = 0.0
    for ev in cv.skill_evidence:
        relation = skill_rel.relation(concept, ev.concept_id)
        if relation == "same":
            if ev.level >= 1.0 and ev.section == "experience":
                best = max(best, LEVEL_WORK)
            elif ev.level >= 1.0 and ev.section == "project":
                best = max(best, LEVEL_PROJECT)
            else:
                best = max(best, LEVEL_LISTED)
        elif relation == "parent" and ev.level >= 1.0 and ev.section in ("experience", "project"):
            best = max(best, LEVEL_PROJECT)
        elif relation == "parent" and ev.level > 0:      # "SQL Server" ở mục Kỹ năng -> SQL cũng mới được liệt kê
            best = max(best, LEVEL_LISTED)
    return best


def _group_level(c: Criterion, cv: CvFacts, skill_rel) -> float:
    """Nhóm "A hoặc B": mức của lựa chọn tốt nhất."""
    return max((_option_level(o, cv, skill_rel) for o in c.fields.get("options", [])), default=0.0)


def _core_option(jd: list[Criterion], required: list[Criterion], types=None, allowed=()):
    """Công nghệ chủ đạo: kỹ năng bắt buộc được nhắc nhiều nhất trong JD (nhắc trong chức danh tính 3 lần); hoà -> None.

    `allowed` (vd ["technology"]): chỉ xét kỹ năng có loại KB trong tập này ("English", "Communication" không phải
    công nghệ chủ đạo).
    """
    options = {o["concept_id"]: o for c in required for o in c.fields.get("options", []) if o.get("concept_id")
               and (not allowed or (types or {}).get(o["concept_id"]) in allowed)}
    if not options:
        return None
    counts = Counter(dict.fromkeys(options, 0))
    for c in jd:
        for cid in set(c.object_concepts or ()):
            if cid in options:
                counts[cid] += 3 if c.type == "title_level" else 1
    (top, n), *rest = counts.most_common()
    if n == 0 or (rest and rest[0][1] == n):
        return None
    return options[top]


def _uses(e, option, skill_rel) -> bool:
    """Công việc có câu (không phủ định) nhắc kỹ năng này (hoặc kỹ năng con), hoặc khai nó ở danh sách công nghệ.

    Cùng cách nhận với tiêu chí `skill_duration` ở bước 3.
    """
    concept, raw = option.get("concept_id"), option.get("raw_term")
    if concept and any(skill_rel.relation(concept, found) in ("same", "parent") for found in e.tech_concepts):
        return True
    for b in e.bullets:
        if b.has_negation:
            continue
        if concept and any(skill_rel.relation(concept, found) in ("same", "parent") for found in b.concepts):
            return True
        if raw and not concept and raw in b.raw_terms:
            return True
    return False


def _skill_depth(c: Criterion, cv: CvFacts, skill_rel, reference_month, window, project=lambda e: 0.0) -> float | None:
    """Độ sâu một nhóm kỹ năng: tháng gần đây tính đủ, tháng cũ tính một nửa, chia cho `window` (36) và kẹp ở 1.

    Vd 24 tháng gần đây + 20 tháng cũ hơn -> (24 + 10) / 36 = 0,94. Thiếu ngày mà chưa đủ 36 -> None (không rõ).
    `project(dự án)`: trọng số của dự án (chỉ khác 0 với tin tuyển thực tập / fresher).
    """
    def weight(e):
        return 1.0 if e.kind in WORK_KINDS else project(e)

    jobs = [e for e in cv.experiences if weight(e) > 0
            and any(_uses(e, o, skill_rel) for o in c.fields.get("options", []))]
    if not jobs:
        return 0.0
    full = weighted_months(jobs, lambda e: e.period, weight, reference_month=reference_month)
    recent = weighted_months(jobs, lambda e: e.period, weight, reference_month=reference_month, window_months=window)
    months = recent.months + 0.5 * (full.months - recent.months)
    if full.undated and months < window:
        return None
    return min(months, window) / window


# --------------------------------------------------------------------------------------------- thời gian đúng nghề

def _relevant_months(cv, rel, reference_month, cap, tau=0.0):
    """(số tháng đúng nghề / cap kẹp ở 1, số tháng). Phần đầu là None (không rõ) khi chưa đủ cap mà còn việc ĐÚNG NGHỀ
    (rel >= tau) thiếu ngày; việc khác nghề thiếu ngày không làm mất số tháng đã biết.

    Phần đầu chỉ cộng `cap` tháng đúng nghề nhất: làm lâu ở việc ít liên quan không bù được cho việc đúng nghề."""
    result = weighted_months(cv.experiences, lambda e: e.period, lambda e: rel.get(e.idx, 0.0),
                             reference_month=reference_month)
    best = result.best_months(cap)
    if best < cap and any(rel.get(e.idx, 0.0) >= tau for e in result.undated):
        return None, result.months
    return best / cap, result.months


def _recency(cv, rel, tau, reference_month, never):
    """Số tháng từ lần cuối làm công việc có rel >= tau: 0 nếu đang làm; None nếu có việc thiếu ngày kết thúc."""
    exact = [e.period for e in cv.experiences if rel.get(e.idx, 0.0) >= tau]
    # đang làm: ghi "hiện tại", hoặc hợp đồng đã bắt đầu và còn hạn tới tháng này
    if any(p.is_current or (p.end_ym and p.end_ym >= reference_month and (p.start_ym or p.end_ym) <= reference_month)
           for p in exact):
        return 0
    if any(p.end_ym is None for p in exact):
        return None
    last = max((p.end_ym for p in exact if p.end_ym and p.end_ym <= reference_month), default=None)
    # nghỉ đã lâu (từ 10 năm) vẫn gần hơn chưa từng làm
    return never if last is None else min(months_since(last, reference_month, never=never), never - 1)


def _level_fit(jd_level, cv_level):
    """Độ khớp cấp bậc: thiếu cấp bị trừ gấp đôi thừa cấp. Vd JD cấp 3: CV cấp 3 -> 1; cấp 4 -> 0,875; cấp 2 -> 0,75."""
    if jd_level is None or cv_level is None:
        return None
    delta = max(-4, min(4, cv_level - jd_level))
    return 1.0 - (0.5 if delta > 0 else 1.0) * abs(delta) / 4


def _years_level(months, table):
    """Cấp bậc suy từ số tháng kinh nghiệm theo bảng `level_from_years`."""
    return max((level for years, level in table if years * 12 <= months), default=0)


def _cv_level(cv, rel, reference_month, cap, prep):
    """Cấp bậc của CV: theo chức danh nhưng không thấp hơn cấp theo số năm, và không cao hơn quá 1 cấp so với số năm.

    Việc đúng nghề thiếu ngày -> không biết số năm: chỉ còn cấp ghi ở chức danh, không có thì None."""
    known, months = _relevant_months(cv, rel, reference_month, cap, 0.5)
    years_level = _years_level(months, prep.level_from_years)
    title_level = cv.level_rank if cv.level_source in (None, "title") else None
    if known is None:
        return None if title_level is None else max(title_level, years_level)
    return min(max(title_level if title_level is not None else years_level, years_level), years_level + 1)


def level_gap(jd: list[Criterion], cv: CvFacts, reference_month: str, *, settings, role_rel) -> int | None:
    """Cấp bậc CV trừ cấp bậc JD (dương = CV cao hơn), đúng cách tính của feature `level_fit`; None khi không so được."""
    by_type: dict[str, list[Criterion]] = {}
    for c in jd:
        by_type.setdefault(c.type, []).append(c)
    title = next(iter(by_type.get("title_level", [])), None)
    jd_level = _jd_level(title, by_type, settings.prep)
    if jd_level is None:
        return None
    rel = dictionary_relevance(cv.experiences, role_targets(title, by_type.get("experience_relevant", [])), role_rel,
                               title.text_raw if title else None)
    cv_level = _cv_level(cv, rel, reference_month, 60, settings.prep)
    return None if cv_level is None else cv_level - jd_level


def _jd_level(title, by_type, prep):
    """Cấp bậc JD: ghi trong chức danh; không có thì suy từ số năm yêu cầu; không có nữa thì từ khoá "thực tập"..."""
    level = title.fields.get("level") if title else None
    if level is not None:
        return level
    mins = [c.fields.get("min_months") for kind in ("experience_relevant", "experience_total")
            for c in by_type.get(kind, []) if c.required and c.fields.get("min_months")]
    # tin chỉ ghi "3+ năm Kubernetes": số năm dùng kỹ năng cũng cho biết cấp bậc
    mins = mins or [c.fields.get("min_months") for c in by_type.get("skill_duration", [])
                    if c.required and c.fields.get("min_months")]
    if mins:
        return _years_level(min(mins), prep.level_from_years)
    text = strip_diacritics(normalize(title.text_raw if title else ""))
    if any(re.search(rf"(?<!\w){re.escape(k)}(?!\w)", text) for k in prep.entry_level_keywords):
        return 1
    return None


# --------------------------------------------------------------------------------------------- BERTScore

def _bert_features(put, jd, by_type, cv, bert_out, rel, settings, bert_error):
    """Các feature dựa trên BERTScore. Thiếu điểm của bất kỳ trách nhiệm nào -> feature trách nhiệm để None."""
    rerank_settings = settings.rerank
    reason = "error" if bert_error else "insufficient"
    resp = by_type.get("responsibility", [])
    best = bert_out.best if bert_out else {}
    weights = {c.criterion_id: 1.0 if c.required else rerank_settings.responsibility.preferred_weight for c in resp}
    have = [c for c in resp if c.criterion_id in best]
    full = bool(have) and len(have) == len(resp)
    total = sum(weights.values())
    put("responsibility_coverage",
        sum(best[c.criterion_id]["R"] * weights[c.criterion_id] for c in have) / total if full else None,
        applies=bool(resp), reason=reason)

    jobs = span_jobs(cv.experiences)
    put("responsibility_in_role", sum(best[c.criterion_id]["R"] *
                      evidence_role_weight(jobs.get(best[c.criterion_id]["span_id"]), rel, settings) *
                      weights[c.criterion_id]
                      for c in have) / total if full else None, applies=bool(resp), reason=reason)
    scored = [best[c.criterion_id]["R"] for c in jd if c.type in SCORED_TYPES and c.criterion_id in best]
    put("criteria_coverage", mean(scored) if scored else None, applies=any(c.type in SCORED_TYPES for c in jd),
        reason=reason)
    domain = [best[c.criterion_id]["R"] for c in by_type.get("domain", []) if c.criterion_id in best]
    put("domain_match", max(domain) if domain else None, applies=bool(by_type.get("domain")), reason=reason)
    put("title_match", bert_out.title_f1 if bert_out else None, applies=bool(by_type.get("title_level")), reason=reason)


def compute_features(jd: list[Criterion], cv: CvFacts, bert_out: CvScores | None,
                     statuses: dict[str, CriterionStatus], reference_month: str, *, settings, role_rel, skill_rel,
                     dense_similarity: float | None = None, bert_error: bool = False) -> FeatureRow:
    """Tính mọi feature của một cặp từ tiêu chí JD, dữ liệu CV và điểm BERTScore."""
    rerank_settings = settings.rerank
    values: dict[str, float | None] = {}
    missing: dict[str, MissingReason] = {}
    by_type: dict[str, list[Criterion]] = {}
    for c in jd:
        by_type.setdefault(c.type, []).append(c)

    def put(key, value, *, applies=True, reason="insufficient"):
        """Ghi một feature (kẹp [0, 1], trừ feature số tháng); None thì ghi lý do thiếu."""
        values[key] = None if value is None else float(value) if key in MONTH_FEATURES else _unit(value)
        if value is None:
            missing[key] = reason if applies else "not_applicable"

    title = next(iter(by_type.get("title_level", [])), None)
    targets = role_targets(title, by_type.get("experience_relevant", []))
    jd_title = title.text_raw if title else None
    rel_kb = dictionary_relevance(cv.experiences, targets, role_rel, jd_title)
    responsibility_ids = [c.criterion_id for c in by_type.get("responsibility", [])]
    jd_level = _jd_level(title, by_type, settings.prep)
    rel = None
    # CV không có câu mô tả nào thì không có BERTScore, nhưng vẫn biết chắc có / không có việc đúng nghề (theo nhóm nghề)
    if bert_out is not None or (not bert_error and not any(e.bullets for e in cv.experiences)):
        closeness = job_closeness(cv.experiences, bert_out, targets, role_rel, settings, jd_title, responsibility_ids)
        rel = job_relevance(cv.experiences, bert_out, targets, role_rel, settings, jd_title, responsibility_ids, jd_level)
    reason = "error" if bert_error else "insufficient"

    _bert_features(put, jd, by_type, cv, bert_out, rel or {}, settings, bert_error)
    tl = rerank_settings.timeline
    cap, never, tau = 60, tl.never_relevant_months, rerank_settings.relevance.tau_rel
    if rel is not None and title is not None:
        experience = _relevant_months(cv, rel, reference_month, cap, tau)[0]
        # Dự án (chỉ tính với tin fresher) có trọng số thấp cho SỐ THÁNG, nhưng "gần đây có làm đúng nghề không" thì xét
        # theo mức liên quan gốc, nếu không dự án đúng nghề cũng bị coi là chưa từng làm
        counted = {e.idx: closeness[e.idx] if rel[e.idx] > 0 else 0.0 for e in cv.experiences}
        recency = _recency(cv, counted, tau, reference_month, never)
        # Tin fresher, bằng chứng duy nhất là dự án đúng nghề không ghi ngày -> "không rõ", như việc làm không ghi ngày
        if recency == never and any(closeness[e.idx] >= tau and undated_project(e, jd_level, settings)
                                    for e in cv.experiences):
            experience = recency = None
        put("relevant_experience", experience)
        put("months_since_relevant", recency)
    else:
        put("relevant_experience", None, applies=title is not None, reason=reason)
        put("months_since_relevant", None, applies=title is not None, reason=reason)
    c2d, _ = _relevant_months(cv, rel_kb, reference_month, cap)
    put("relevant_experience_kb", c2d if targets else None, applies=bool(targets))
    put("months_since_relevant_kb", _recency(cv, rel_kb, 1.0, reference_month, never) if targets else None,
        applies=bool(targets))

    cv_level = _cv_level(cv, rel_kb, reference_month, cap, settings.prep)
    put("level_fit", _level_fit(jd_level, cv_level), applies=jd_level is not None)

    groups = by_type.get("skill_group", [])
    required = [c for c in groups if c.required]
    preferred = [c for c in groups if not c.required]
    levels = [_group_level(c, cv, skill_rel) for c in required]
    put("required_skill_coverage", _mean(levels), applies=bool(required))
    put("preferred_skill_coverage", _mean([_group_level(c, cv, skill_rel) for c in preferred]), applies=bool(preferred))
    core = _core_option(jd, required, getattr(skill_rel, "types", None), rerank_settings.features.core_tech_types)
    put("core_tech_evidence", _option_level(core, cv, skill_rel) if core else None, applies=core is not None)
    put("required_skill_depth",
        _mean([_skill_depth(c, cv, skill_rel, reference_month, tl.recency_window_months,
                            lambda e: project_weight(e, jd_level, settings)) for c in required]),
        applies=bool(required))
    put("document_similarity", dense_similarity)

    ordered = {k: values.get(k) for k in ALL_FEATURES}
    return FeatureRow(ordered, missing)
