"""Trich feature cua mot cap JD/CV, doc lap voi cac cap khac (rr-4.0, plan F02-F05).

So chu voi chu -> BERTScore:
    title_match              F1 chuc danh JD voi chuc danh 3 cong viec gan nhat (max)
    responsibility_coverage  trung binh co trong so (bat buoc 1, uu tien `preferred_weight`) cua R cau bang chung
                             tot nhat moi trach nhiem
    responsibility_in_role   nhu responsibility_coverage, nhan them g(cong viec chua cau bang chung):
                             rel(job) / `b_role.project` / `b_role.other`
    criteria_coverage        trung binh R tot nhat tren moi tieu chi duoc cham (trach nhiem, cau ky nang, mien
                             nghiep vu)
    domain_match             max R cua tieu chi mien nghiep vu (chi de giai thich, khong vao model)
    relevant_experience      min(sum thang x rel(job), 60) / 60  (khu chong, khong chia nguong JD)
    months_since_relevant    so thang tu lan cuoi lam cong viec co rel >= tau_rel (0 dang lam, 120 chua tung)
Su kien co cau truc:
    required_skill_coverage  trung binh muc bang chung cac nhom ky nang bat buoc: cong viec 1,0 · du an hoac khai niem
                             con trong cong viec 0,8 · chi liet ke 0,5 · khong co 0
    preferred_skill_coverage nhu tren cho nhom ky nang uu tien
    core_tech_evidence       muc bang chung cua cong nghe chu dao (nhac nhieu nhat trong JD, chuc danh tinh 3 lan)
    required_skill_depth     trung binh min(thang dung nhom bat buoc, 36) / 36; thang trong 36 thang gan nhat x1,
                             cu hon x0,5
    level_fit                khop cap; JD khong ghi cap -> suy tu nguong nam hoac tu khoa thuc tap / moi tot nghiep
    relevant_experience_kb   nhu relevant_experience / months_since_relevant nhung rel theo nhom nghe KB (Model L)
    months_since_relevant_kb
    document_similarity      cosine tai lieu (ca hai model)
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
from cvmatch.stage3_score_and_rank.step3_criterion_status import _WORK
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import CvFacts
from cvmatch.stage3_score_and_rank.step4_job_relevance import (
    dictionary_relevance, evidence_role_weight, job_relevance, role_targets, span_jobs,
)
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES

MissingReason = Literal["not_applicable", "insufficient", "error"]
MONTH_FEATURES = frozenset(("months_since_relevant", "months_since_relevant_kb"))
LEVEL_WORK, LEVEL_PROJECT, LEVEL_LISTED = 1.0, 0.8, 0.5


@dataclass(frozen=True)
class FeatureRow:
    values: dict[str, float | None]
    missing_reason: dict[str, MissingReason]


def _mean(values):
    return None if not values or None in values else mean(values)


def _unit(value):
    return min(1.0, max(0.0, float(value)))


# --------------------------------------------------------------------------------------------- ky nang (su kien)

def _option_level(option, cv: CvFacts, skill_rel) -> float:
    concept, raw = option.get("concept_id"), option.get("raw_term")
    if raw and not concept:
        lv = cv.raw_skill_levels.get(raw, 0.0)
        return LEVEL_WORK if lv >= 1.0 else LEVEL_LISTED if lv > 0 else 0.0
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
    return best


def _group_level(c: Criterion, cv: CvFacts, skill_rel) -> float:
    return max((_option_level(o, cv, skill_rel) for o in c.fields.get("options", [])), default=0.0)


def _core_option(jd: list[Criterion], required: list[Criterion], types=None, allowed=()):
    """Cong nghe chu dao: concept bat buoc nhac nhieu nhat trong JD (chuc danh tinh 3 lan); hoa -> None.
    `allowed` (vd ["technology"]): chi xet concept co loai KB thuoc tap nay ("English", "Communication" khong phai
    cong nghe chu dao)."""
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
    concept, raw = option.get("concept_id"), option.get("raw_term")
    for b in e.bullets:
        if b.has_negation:
            continue
        if concept and any(skill_rel.relation(concept, found) in ("same", "parent") for found in b.concepts):
            return True
        if raw and not concept and raw in b.raw_terms:
            return True
    return False


def _skill_depth(c: Criterion, cv: CvFacts, skill_rel, reference_month, window) -> float | None:
    jobs = [e for e in cv.experiences if e.kind in _WORK
            and any(_uses(e, o, skill_rel) for o in c.fields.get("options", []))]
    if not jobs:
        return 0.0
    full = weighted_months(jobs, lambda e: e.period, lambda e: 1.0, reference_month=reference_month)
    recent = weighted_months(jobs, lambda e: e.period, lambda e: 1.0, reference_month=reference_month, window_months=window)
    m = recent.months + 0.5 * (full.months - recent.months)
    if full.undated and m < window:
        return None
    return min(m, window) / window


# --------------------------------------------------------------------------------------------- thoi gian dung nghe

def _relevant_months(cv, rel, reference_month, cap):
    res = weighted_months(cv.experiences, lambda e: e.period, lambda e: rel.get(e.idx, 0.0), reference_month=reference_month)
    if res.undated and res.months < cap:
        return None, res.months
    return min(res.months, cap) / cap, res.months


def _recency(cv, rel, tau, reference_month, never):
    exact = [e.period for e in cv.experiences if rel.get(e.idx, 0.0) >= tau]
    if any(p.is_current for p in exact):
        return 0
    if any(p.end_ym is None for p in exact):
        return None
    last = max((p.end_ym for p in exact if p.end_ym and p.end_ym <= reference_month), default=None)
    return months_since(last, reference_month, never=never)


def _level_fit(jd_level, cv_level):
    if jd_level is None or cv_level is None:
        return None
    delta = max(-4, min(4, cv_level - jd_level))
    return 1.0 - (0.5 if delta > 0 else 1.0) * abs(delta) / 4


def _years_level(months, table):
    return max((level for years, level in table if years * 12 <= months), default=0)


def _jd_level(title, by_type, prep):
    level = title.fields.get("level") if title else None
    if level is not None:
        return level
    mins = [c.fields.get("min_months") for kind in ("experience_relevant", "experience_total")
            for c in by_type.get(kind, []) if c.fields.get("min_months")]
    if mins:
        return _years_level(min(mins), prep.level_from_years)
    text = strip_diacritics(normalize(title.text_raw if title else ""))
    if any(re.search(rf"(?<!\w){re.escape(k)}(?!\w)", text) for k in prep.entry_level_keywords):
        return 1
    return None


# --------------------------------------------------------------------------------------------- BERTScore

def _bert_features(put, jd, by_type, cv, bert_out, rel, settings, bert_error):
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


def extract(jd: list[Criterion], cv: CvFacts, bert_out: CvScores | None, statuses: dict[str, CriterionStatus],
            reference_month: str, *, settings, role_rel, skill_rel, dense_similarity: float | None = None,
            bert_error: bool = False) -> FeatureRow:
    """Tinh feature tu tieu chi, du lieu CV va trang thai da cham cua mot cap."""
    rerank_settings = settings.rerank
    values: dict[str, float | None] = {}
    missing: dict[str, MissingReason] = {}
    by_type: dict[str, list[Criterion]] = {}
    for c in jd:
        by_type.setdefault(c.type, []).append(c)

    def put(key, value, *, applies=True, reason="insufficient"):
        values[key] = None if value is None else float(value) if key in MONTH_FEATURES else _unit(value)
        if value is None:
            missing[key] = reason if applies else "not_applicable"

    title = next(iter(by_type.get("title_level", [])), None)
    targets = role_targets(title, by_type.get("experience_relevant", []))
    rel_kb = dictionary_relevance(cv.experiences, targets, role_rel)
    rel = job_relevance(cv.experiences, bert_out, targets, role_rel, settings) if bert_out is not None else None
    reason = "error" if bert_error else "insufficient"

    _bert_features(put, jd, by_type, cv, bert_out, rel or {}, settings, bert_error)
    tl = rerank_settings.timeline
    cap, never, tau = 60, tl.never_relevant_months, rerank_settings.relevance.tau_rel
    if rel is not None and title is not None:
        put("relevant_experience", _relevant_months(cv, rel, reference_month, cap)[0])
        put("months_since_relevant", _recency(cv, rel, tau, reference_month, never))
    else:
        put("relevant_experience", None, applies=title is not None, reason=reason)
        put("months_since_relevant", None, applies=title is not None, reason=reason)
    c2d, kb_months = _relevant_months(cv, rel_kb, reference_month, cap)
    put("relevant_experience_kb", c2d if targets else None, applies=bool(targets))
    put("months_since_relevant_kb", _recency(cv, rel_kb, 1.0, reference_month, never) if targets else None,
        applies=bool(targets))

    jd_level = _jd_level(title, by_type, settings.prep)
    years_level = _years_level(kb_months, settings.prep.level_from_years)
    title_level = cv.level_rank if cv.level_source in (None, "title") else None
    cv_level = min(max(title_level if title_level is not None else years_level, years_level), years_level + 1)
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
        _mean([_skill_depth(c, cv, skill_rel, reference_month, tl.recency_window_months) for c in required]),
        applies=bool(required))
    put("document_similarity", dense_similarity)

    ordered = {k: values.get(k) for k in ALL_FEATURES}
    return FeatureRow(ordered, missing)
