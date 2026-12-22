"""Tinh trang thai tieu chi cung (thiet ke rerank muc 8 va 9)."""

from __future__ import annotations

from functools import lru_cache

from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness, SkillRelations
from cvmatch.shared.text_tools.education_and_languages import certificate_name, degree_level
from cvmatch.shared.text_tools.word_lists import TagLexicon
from cvmatch.shared.text_tools.pattern_lists import refers_to_jd_role
from cvmatch.shared.work_timeline import weighted_months
from cvmatch.stage3_score_and_rank.criteria import STATUS_ORDER, Criterion, CriterionStatus, Status
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import CvFacts

_DURATION = {"experience_total", "experience_relevant", "skill_duration", "context_duration"}
_WORK = {"job", "intern"}
_DEGREES = {name: i for i, name in enumerate(("college", "bachelor", "master", "phd"), 1)}


def _evidence(span_ids):
    return [{"span_id": s} for s in dict.fromkeys(s for s in span_ids if s)]


def _and_status(statuses):
    return min(statuses, key=STATUS_ORDER.__getitem__, default="unknown")


def skill_and_status(criteria: list[Criterion], statuses: dict[str, CriterionStatus], *,
                     required: bool = True) -> Status:
    """Gop AND cac nhom ky nang cung loai bat buoc hoac uu tien."""
    return _and_status(statuses[c.criterion_id].status for c in criteria
                       if c.type == "skill_group" and c.required == required and c.criterion_id in statuses)


def _skill_option(option, facts, rel):
    concept = option.get("concept_id")
    raw = option.get("raw_term")
    matches: list[tuple[float, str | None]] = []
    if concept:
        for ev in facts.skill_evidence:
            relation = rel.relation(concept, ev.concept_id)
            if relation == "same":
                matches.append((round(ev.level, 1), ev.span_id))
            elif relation == "parent" and ev.level >= 1:
                matches.append((0.8, ev.span_id))
    elif raw:
        matches.append((facts.raw_skill_levels.get(raw, 0.0), None))

    negated = []
    for exp in facts.experiences:
        for b in exp.bullets:
            if concept:
                relations = {rel.relation(concept, found) for found in b.concepts}
                level = 1.0 if "same" in relations else 0.8 if "parent" in relations else 0.0
            else:
                level = float(bool(raw and raw in b.raw_terms))
            if level == 1.0 and b.has_negation:
                negated.append(b.span_id)
            elif level and not b.has_negation and (concept or facts.raw_skill_levels.get(raw) == 1.0):
                matches.append((level, b.span_id))

    best = max((level for level, _ in matches), default=0.0)
    if best >= 0.8:
        status = "met"
    elif best >= 0.6:
        status = "partial"
    else:
        return ("not_met" if negated else "unknown"), best, _evidence(negated)
    return status, best, _evidence(s for level, s in matches if level == best)


def informative(facts: CvFacts, min_bullets: int) -> bool:
    """CV co du mo ta kinh nghiem / du an de viec 'khong thay ky nang' mang thong tin."""
    return sum(1 for e in facts.experiences for b in e.bullets if b.text_raw.strip()) >= min_bullets


def _skill_group(c, facts, rel, min_bullets=2):
    options = [_skill_option(o, facts, rel) for o in c.fields.get("options", [])]
    status, level, evidence = max(options, key=lambda o: (STATUS_ORDER[o[0]], o[1]),
                                  default=("unknown", 0.0, []))
    value = {"level": level}
    if status == "unknown":
        # not_found: CV du thong tin ma khong thay o muc ky nang, technologies hay gach nao; sparse: CV qua so sai.
        # Ca hai van la "chua thay", khong phai bang chung ung vien khong co ky nang.
        value["reason"] = "not_found" if informative(facts, min_bullets) else "sparse"
    return CriterionStatus(c.criterion_id, status, value, evidence)


def _role_weight(exp, targets, rel):
    if exp.kind not in _WORK:
        return 0.0
    return max((rel(g, exp.role_group) for g in targets), default=0.0)


def _duration(c, facts, role_rel, reference_month, skill_rel=None, targets=()):
    f = c.fields
    threshold = f["min_months"]
    # "N nam o vi tri tuong duong": dong yeu cau tro ve chuc danh JD ma khong ghi nhom nghe -> dung nhom nghe cua chuc
    # danh JD (JD nap truoc khi bo doc sua van co role_groups rong). Vai tro ghi rieng ma chua phan loai -> giu unknown.
    role_groups = list(f.get("role_groups") or (targets if refers_to_jd_role(c.text_raw) else ()))
    if c.type == "experience_relevant" and not role_groups:
        return CriterionStatus(c.criterion_id, "unknown", {"months": 0, "threshold": threshold,
                                                           "has_undated": False})
    concept, raw, tag = f.get("concept_id"), f.get("raw_term"), f.get("env_tag")
    # "Kubernetes or EKS" -> any_of; cau nhac concept con (ASP.NET Core cho .NET Core) cung tinh (R-real, 2026-12-13)
    wanted = list(dict.fromkeys([*([concept] if concept else []), *(f.get("any_of") or [])]))

    def mentions(b):
        if not wanted:
            return raw in b.raw_terms
        if skill_rel is None:
            return any(w in b.concepts for w in wanted)
        return any(skill_rel.relation(w, found) in ("same", "parent") for w in wanted for found in b.concepts)

    weights, span_ids = {}, []
    for e in facts.experiences:
        bullets = [b for b in e.bullets if not b.has_negation]
        if c.type == "experience_total":
            weight = float(e.kind in _WORK and not {"course", "personal"}.intersection(e.env_tags))
        elif c.type == "experience_relevant":
            weight = _role_weight(e, role_groups, role_rel)
        else:
            if concept or raw:
                # Bang skill_evidence chi giu mot dong moi concept, khong co khoa cua muc technologies.
                bullets = [b for b in bullets if mentions(b)]
            weight = float((tag is None or tag in e.env_tags) and
                           (bool(bullets) if concept or raw or c.type == "skill_duration" else True))
        if weight:
            weights[e.idx] = weight
            span_ids.extend(b.span_id for b in bullets)
    result = weighted_months(facts.experiences, lambda e: e.period, lambda e: weights.get(e.idx, 0.0),
                             reference_month=reference_month)
    status = "met" if result.months >= threshold else "unknown" if result.undated else "not_met"
    value = {"months": result.months, "threshold": threshold, "has_undated": bool(result.undated)}
    return CriterionStatus(c.criterion_id, status, value, _evidence(span_ids))


@lru_cache(maxsize=8)
def _domain_lexicon(path):
    return TagLexicon.from_file(path, "domains")


def _domain(c, facts, settings):
    """Mien khac hoac khong co mien deu chua xac nhan duoc mien JD."""
    target = c.fields["domain"]
    lex = _domain_lexicon(settings.config_dir / settings.rerank.context.domains_file)
    domains = {e.domain for e in facts.experiences if e.domain}
    matched = [target] if target in domains else sorted(d for d in domains if lex.is_adjacent(d, target))
    status = "met" if target in matched else "partial" if matched else "unknown"
    span_ids = (b.span_id for e in facts.experiences if e.domain in matched for b in e.bullets
                if not b.has_negation and e.domain in lex.find(b.text_raw))
    return CriterionStatus(c.criterion_id, status, {"domain": target, "matched_domains": matched},
                           _evidence(span_ids))


def _education(c, facts, targets, role_rel, reference_month):
    f = c.fields
    level, majors = f.get("level"), f.get("majors") or ["any"]
    rank = _DEGREES.get(level, 0)
    choices = []
    for edu in facts.education:
        if not edu.level and not edu.major_group:
            continue
        # CV khong ghi bac ("Information Technology, PTIT") nhung truong nam trong schools.yaml (deu la dai hoc /
        # hoc vien) -> bac dai hoc
        canonical = degree_level(edu.level) or ("bachelor" if getattr(edu, "school_tags", None) else None)
        actual = _DEGREES.get(canonical, 0)
        studying = getattr(edu, "status", None) == "studying"
        if rank and not actual:
            status = "unknown"
        elif actual < rank:
            status = "not_met"
        elif "any" in majors or edu.major_group in majors:
            # dang hoc dung bac / nganh: chua tot nghiep -> mot phan (khong phai "chua thay")
            status = "partial" if studying and rank else "met"
        else:
            status = "partial" if edu.major_group else "unknown"
        choices.append((status, actual, canonical or edu.level, edu.major_group,
                        (studying, getattr(edu, "expected_end_ym", None))))
    status, _, actual_level, major_group, (studying, expected_end) = max(
        choices, key=lambda e: (STATUS_ORDER[e[0]], e[1]), default=("unknown", 0, None, None, (False, None)))
    value = {"level": actual_level, "major_group": major_group,
             "required_level": level, "majors": majors}
    if studying:
        value.update(studying=True, expected_end_ym=expected_end)
    evidence = []
    # M03 ghi equivalent_default_months tu config neu JD cho tuong duong; null la khong cho.
    threshold = f.get("equivalent_months")
    if threshold is not None and status != "met":
        result = weighted_months(facts.experiences, lambda e: e.period,
                                 lambda e: _role_weight(e, targets, role_rel), reference_month=reference_month)
        value.update(months=result.months, threshold=threshold, has_undated=bool(result.undated))
        if result.months >= threshold:
            status = "met"
            value["equivalent"] = True
            evidence = _evidence(b.span_id for e in facts.experiences if _role_weight(e, targets, role_rel)
                                 for b in e.bullets if not b.has_negation)
        elif status == "not_met" and (result.undated or not targets):
            status = "unknown"
    return CriterionStatus(c.criterion_id, status, value, evidence)


def _cert_names(certificates):
    names = set()
    for cert in certificates:
        if isinstance(cert, dict):
            cert = next((v for k in ("name", "title", "certificate", "certification", "text")
                         if isinstance(v := cert.get(k), str) and v.strip()), "")
        if isinstance(cert, str) and (name := certificate_name(cert)):
            names.add(name)
    return names


def _cert(c, facts):
    names = _cert_names(facts.certificates)
    required = _cert_names([c.fields["name"], *c.fields.get("equivalents", [])])
    matched = sorted(names & required)
    # rr-4.0 (F10): co chung chi KHAC khong chung minh la khong co chung chi can -> xac minh nhu khi CV khong ghi gi
    # (truoc day: not_met -> bi chan, khai them thong tin lai bi phat nang hon).
    status = "met" if matched else "unknown"
    return CriterionStatus(c.criterion_id, status, {"name": c.fields["name"], "matched": matched})


def _language(c, facts):
    lang, threshold = c.fields["lang"], c.fields["cefr"]
    best = max((l for l in facts.languages if l.lang == lang), key=lambda l: l.cefr, default=None)
    # cv_language da quy doi diem thi sang CEFR (A1=1 .. C2=6); real co sai so khi doc lai.
    cefr = round(best.cefr, 4) if best else None
    if cefr is None:
        status = "unknown"
    elif cefr >= threshold:
        status = "met"
    else:
        status = "partial" if cefr >= threshold - 1 else "not_met"
    return CriterionStatus(c.criterion_id, status, {"lang": lang, "cefr": cefr, "threshold": threshold,
                                                    "text": best.text if best else None})


def hard_status(criteria: list[Criterion], facts: CvFacts, *, settings, snapshot, reference_month: str,
                role_rel=None, skill_rel=None) -> dict[str, CriterionStatus]:
    """Cham cac tieu chi cung; bo qua trach nhiem va chuc danh/cap bac."""
    role_rel = role_rel if role_rel is not None else RoleGroupRelatedness.from_config(snapshot, settings.retrieve.role)
    skill_rel = skill_rel if skill_rel is not None else SkillRelations(snapshot)
    title_groups = {g["group"] for c in criteria if c.type == "title_level" for g in c.fields.get("target_groups", [])}
    targets = title_groups or {g for c in criteria if c.type == "experience_relevant" for g in c.fields["role_groups"]}
    out = {}
    for c in criteria:
        if c.type == "skill_group":
            result = _skill_group(c, facts, skill_rel, settings.rerank.gate.informative_min_bullets)
        elif c.type in _DURATION:
            result = _duration(c, facts, role_rel, reference_month, skill_rel, sorted(title_groups))
        elif c.type == "domain":
            result = _domain(c, facts, settings)
        elif c.type == "education":
            result = _education(c, facts, targets, role_rel, reference_month)
        elif c.type == "certification":
            result = _cert(c, facts)
        elif c.type == "language":
            result = _language(c, facts)
        else:
            continue
        out[c.criterion_id] = result
    return out
