"""Bước 3.3b: trạng thái của các tiêu chí CÓ CẤU TRÚC (kỹ năng, số năm, miền, học vấn, chứng chỉ, ngoại ngữ).

Khác trách nhiệm (so chữ bằng BERTScore), các tiêu chí này so bằng dữ kiện:
    skill_group        nhóm "A hoặc B": lấy lựa chọn tốt nhất. Bằng chứng 1,0 / 0,8 -> đạt, 0,6 (chỉ liệt kê) -> một
                       phần, chỉ có câu phủ định -> không đạt, không thấy -> không rõ.
    *_duration, experience_*   số tháng trên lưới tháng (không cộng trùng) so với ngưỡng
    domain             miền nghiệp vụ của các công việc; miền kề cận -> một phần
    education          bậc học và ngành; có "hoặc kinh nghiệm tương đương" thì số năm đúng nghề có thể thay bằng cấp
    certification      có chứng chỉ (hoặc chứng chỉ tương đương) -> đạt; không thấy -> không rõ (không phạt)
    language           điểm CEFR so với ngưỡng; thiếu tối đa 1 bậc -> một phần

Nguyên tắc: "không rõ" khi CV thiếu thông tin, "không đạt" chỉ khi có dữ liệu chứng minh thiếu.
"""

from __future__ import annotations

import re
from functools import lru_cache

from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness, SkillRelations
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics
from cvmatch.shared.text_tools.education_and_languages import LanguageTests, certificate_name, degree_level
from cvmatch.shared.text_tools.word_lists import TagLexicon
from cvmatch.shared.text_tools.pattern_lists import refers_to_jd_role
from cvmatch.shared.work_timeline import weighted_months
from cvmatch.stage3_score_and_rank.criteria import STATUS_ORDER, Criterion, CriterionStatus, Status
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import CvFacts

_DURATION = {"experience_total", "experience_relevant", "skill_duration", "context_duration"}
WORK_KINDS = {"job", "intern"}
PROJECT_KINDS = {"project_team", "project_personal"}
_LISTED = 0.6          # mức bằng chứng của kỹ năng chỉ được liệt kê
# Nhóm "Business" gộp nhiều nghề. Hai chức danh cùng nhóm mà khác nghề con (quản lý dự án / phân tích nghiệp vụ) thì
# chỉ là gần nghề. Chức danh không rõ nghề con ("ERP consultant") vẫn tính như cùng nghề.
_BUSINESS_ROLES = {
    "analyst": re.compile(r"business analy|system analy|phân tích nghiệp vụ|phân tích kinh doanh|(?<!\w)ba(?!\w)"),
    "project": re.compile(r"project (?:manage|lead)|scrum master|(?:quản lý|quản trị|trưởng) dự án|(?<!\w)pm(?!\w)"),
    "product": re.compile(r"product (?:owner|manage|lead)|quản lý sản phẩm|(?<!\w)po(?!\w)"),
}
# bậc học -> thứ hạng (cao đẳng 1 < đại học 2 < thạc sĩ 3 < tiến sĩ 4)
_DEGREES = {name: i for i, name in enumerate(("college", "bachelor", "master", "phd"), 1)}


def _evidence(span_ids):
    """Danh sách bằng chứng [{span_id}] từ các mã câu (bỏ trùng, bỏ rỗng)."""
    return [{"span_id": s} for s in dict.fromkeys(s for s in span_ids if s)]


def _and_status(statuses):
    """Gộp kiểu "và": lấy trạng thái KÉM nhất."""
    return min(statuses, key=STATUS_ORDER.__getitem__, default="unknown")


def skill_and_status(criteria: list[Criterion], statuses: dict[str, CriterionStatus], *,
                     required: bool = True) -> Status:
    """Trạng thái chung của mọi nhóm kỹ năng bắt buộc (hoặc ưu tiên): nhóm kém nhất quyết định."""
    return _and_status(statuses[c.criterion_id].status for c in criteria
                       if c.type == "skill_group" and c.required == required and c.criterion_id in statuses)


def _skill_option(option, facts, rel):
    """Một lựa chọn trong nhóm kỹ năng -> (trạng thái, mức bằng chứng tốt nhất, bằng chứng, nguồn).

    Nguồn ({"source": ...}) chỉ có khi không trích được câu nào: "tech" (khai ở danh sách công nghệ), "listed" (chỉ ở
    mục Kỹ năng / Ngoại ngữ), "via" (suy từ kỹ năng con, kèm mã `via`), "via_listed" (kỹ năng con cũng chỉ được liệt kê:
    CV ghi "SQL Server, MySQL" ở mục Kỹ năng thì có biết SQL, nhưng mới là một phần).
    """
    concept = option.get("concept_id")
    raw = option.get("raw_term")
    matches: list[tuple[float, str | None]] = []
    origins: list[tuple[float, dict]] = []
    if concept:
        for ev in facts.skill_evidence:
            relation = rel.relation(concept, ev.concept_id)
            if relation == "same":
                matches.append((round(ev.level, 1), ev.span_id))
                origins.append((round(ev.level, 1), {"source": "tech" if ev.level >= 1 else "listed"}))
            elif relation == "parent" and ev.level >= 1:
                matches.append((0.8, ev.span_id))
                origins.append((0.8, {"source": "via", "via": ev.concept_id}))
            elif relation == "parent" and ev.level >= _LISTED:
                matches.append((_LISTED, None))
                origins.append((_LISTED, {"source": "via_listed", "via": ev.concept_id}))
    elif raw:
        level = facts.raw_skill_levels.get(raw, 0.0)
        matches.append((level, None))
        origins.append((level, {"source": "tech" if level >= 1 else "listed"}))

    # Duyệt từng gạch đầu dòng: câu nhắc kỹ năng (không phủ định) là bằng chứng; câu phủ định ghi riêng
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
        return ("not_met" if negated else "unknown"), best, _evidence(negated), {}
    evidence = _evidence(s for level, s in matches if level == best)
    origin = next((o for level, o in origins if level == best), {})
    if evidence and origin.get("source") != "via":      # câu trích đã nói thay; riêng "suy từ kỹ năng con" luôn phải nói rõ
        origin = {}
    return status, best, evidence, origin


def informative(facts: CvFacts, min_bullets: int) -> bool:
    """CV có đủ mô tả kinh nghiệm / dự án để việc "không thấy kỹ năng" mang ý nghĩa (không phải do CV sơ sài)."""
    return sum(1 for e in facts.experiences for b in e.bullets if b.text_raw.strip()) >= min_bullets


def _skill_group(c, facts, rel, min_bullets=2, lang_of=None):
    """Nhóm "A hoặc B": lấy lựa chọn có trạng thái tốt nhất. Kỹ năng là một ngôn ngữ thì tính cả điểm thi ngoại ngữ."""
    options = [_skill_option(o, facts, rel) for o in c.fields.get("options", [])]
    status, level, evidence, origin = max(options, key=lambda o: (STATUS_ORDER[o[0]], o[1]),
                                          default=("unknown", 0.0, [], {}))
    if status != "met" and lang_of is not None:
        wanted = {lang_of(o["concept_id"]) for o in c.fields.get("options", []) if o.get("concept_id")} - {None}
        test = max((l for l in facts.languages if l.lang in wanted), key=lambda l: l.cefr, default=None)
        if test is not None:      # "TOEIC 695" chứng minh có tiếng Anh dù mục Kỹ năng không ghi
            status, origin = "met", {"source": "language", "text": test.text}
    value = {"level": level, **origin}
    if status == "unknown":
        # not_found: CV đủ thông tin mà không thấy kỹ năng ở mục kỹ năng, công nghệ hay gạch nào; sparse: CV quá sơ sài.
        # Cả hai vẫn là "chưa thấy", không phải bằng chứng ứng viên không có kỹ năng.
        value["reason"] = "not_found" if informative(facts, min_bullets) else "sparse"
    return CriterionStatus(c.criterion_id, status, value, evidence)


def _business_roles(title) -> set[str]:
    text = normalize(title or "")
    return {role for role, pattern in _BUSINESS_ROLES.items() if pattern.search(text)}


def role_weight(exp, targets, rel, jd_title=None, any_kind=False):
    """Trọng số "đúng nghề" của một mục: 0 nếu không phải đi làm; cùng nhóm 1,0; nhóm kề 0,6; khác 0.

    Chức danh ghép ("System Engineer and Business Analyst") lấy nghề gần JD nhất. Cùng nhóm Business nhưng khác nghề con
    với chức danh JD (`jd_title`) -> như nhóm kề.
    """
    if exp.kind not in WORK_KINDS and not any_kind:
        return 0.0
    groups = (exp.role_group, *exp.title_role_groups)
    weight = max((rel(g, group) for g in targets for group in groups), default=0.0)
    if weight == 1.0 and "Business" in targets and "Business" in groups:
        wanted, has = _business_roles(jd_title), _business_roles(exp.title_raw)
        if wanted and has and not wanted & has:
            return rel.adjacent
    return weight


def _silent_about_tech(experience, types) -> bool:
    """Việc làm không nhắc công nghệ nào: không biết đã dùng gì, khác với việc ghi rõ dùng công nghệ khác."""
    found = {*experience.tech_concepts, *(x for b in experience.bullets for x in b.concepts)}
    return experience.kind in WORK_KINDS and not any(types.get(x) == "technology" for x in found)


def _duration(c, facts, role_rel, reference_month, skill_rel=None, targets=(), jd_title=None):
    """Tiêu chí thời gian: cộng số tháng của các mục thoả điều kiện trên lưới tháng, so với `min_months`.

    experience_total: mọi việc làm (trừ bài tập, dự án cá nhân) · experience_relevant: theo trọng số đúng nghề ·
    skill_duration: mục có câu nhắc kỹ năng hoặc khai kỹ năng ở danh sách công nghệ · context_duration: mục có thẻ bối cảnh.
    """
    f = c.fields
    threshold = f["min_months"]
    # "N năm ở vị trí tương đương": trỏ về chức danh JD mà không ghi nhóm nghề -> dùng nhóm nghề của chức danh JD.
    # Vai trò ghi riêng mà chưa phân loại được -> giữ "không rõ".
    role_groups = list(f.get("role_groups") or (targets if refers_to_jd_role(c.text_raw) else ()))
    if c.type == "experience_relevant" and not role_groups:
        return CriterionStatus(c.criterion_id, "unknown", {"months": 0, "threshold": threshold,
                                                           "has_undated": False})
    concept, raw, tag = f.get("concept_id"), f.get("raw_term"), f.get("env_tag")
    # "Kubernetes or EKS" -> any_of; câu nhắc kỹ năng con (ASP.NET Core cho .NET Core) cũng tính
    wanted = list(dict.fromkeys([*([concept] if concept else []), *(f.get("any_of") or [])]))

    def is_wanted(found):
        """Mã kỹ năng này có phải kỹ năng được hỏi (hoặc kỹ năng con của nó) không."""
        return any(w == found or (skill_rel is not None and skill_rel.relation(w, found) in ("same", "parent"))
                   for w in wanted)

    def mentions(b):
        """Gạch đầu dòng có nhắc kỹ năng được hỏi không."""
        return any(map(is_wanted, b.concepts)) if wanted else raw in b.raw_terms

    weights, span_ids = {}, []
    for e in facts.experiences:
        bullets = [b for b in e.bullets if not b.has_negation]
        if c.type == "experience_total":
            weight = float(e.kind in WORK_KINDS and not {"course", "personal"}.intersection(e.env_tags))
        elif c.type == "experience_relevant":
            # dòng nêu rõ một chức danh khác ("3 năm Project Manager" trong tin BA) -> so với chức danh đó
            weight = role_weight(e, role_groups, role_rel, f.get("title") or jd_title)
        else:
            if concept or raw:
                # Phải duyệt từng gạch: bảng skill_evidence chỉ giữ MỘT bằng chứng mỗi kỹ năng, không biết mục nào.
                bullets = [b for b in bullets if mentions(b)]
            used = bool(bullets) or any(map(is_wanted, e.tech_concepts))
            weight = float((tag is None or tag in e.env_tags) and
                           (used if concept or raw or c.type == "skill_duration" else True))
        if weight:
            weights[e.idx] = weight
            span_ids.extend(b.span_id for b in bullets)
    result = weighted_months(facts.experiences, lambda e: e.period, lambda e: weights.get(e.idx, 0.0),
                             reference_month=reference_month)
    # Thiếu tháng nhưng có thể bù được -> "không rõ" thay vì "không đạt":
    # - có mục thiếu ngày;
    # - (số năm đúng nghề) có việc làm chưa xếp được nhóm nghề, hoặc nhóm nghề khác chỉ là đoán từ phần mô tả: "chưa rõ
    #   nghề" không phải "khác nghề".
    unclassified = c.type == "experience_relevant" and any(
        e.kind in WORK_KINDS and (not e.role_group or (e.role_group_src == "text" and e.idx not in weights)) and not {"course", "personal"}.intersection(e.env_tags)
        for e in facts.experiences)
    # - (thời gian dùng kỹ năng) CV có kỹ năng này nhưng không gắn với công việc / dự án nào: "không rõ bao lâu" không
    #   phải "0 tháng". Tương tự khi còn việc làm cùng nghề không ghi công nghệ nào mà cộng vào thì đủ tháng: CV ghi
    #   Flutter ở đồ án 6 tháng, còn 14 tháng "Mobile Developer" không nói dùng gì.
    unplaced = False
    if c.type == "skill_duration" and result.months < threshold and (
            any(is_wanted(ev.concept_id) for ev in facts.skill_evidence)
            or bool(raw and facts.raw_skill_levels.get(raw))):
        types = getattr(skill_rel, "types", None) or {}
        possible = {**weights, **{e.idx: 1.0 for e in facts.experiences if e.idx not in weights
                                  and _silent_about_tech(e, types) and role_weight(e, targets, role_rel, jd_title) > 0}}
        unplaced = not weights or weighted_months(
            facts.experiences, lambda e: e.period, lambda e: possible.get(e.idx, 0.0),
            reference_month=reference_month).months >= threshold
    status = ("met" if result.months >= threshold
              else "unknown" if result.undated or unclassified or unplaced else "not_met")
    value = {"months": result.months, "threshold": threshold, "has_undated": bool(result.undated)}
    if unclassified:
        value["has_unclassified"] = True
    if any(0 < w < 1 for w in result.month_weights):
        value["has_adjacent"] = True       # số tháng gồm cả nghề gần, tính theo hệ số
    if unplaced:
        value["duration_unstated"] = True
    return CriterionStatus(c.criterion_id, status, value, _evidence(span_ids))


@lru_cache(maxsize=8)
def _language_tests(path):
    return LanguageTests.from_file(path)


@lru_cache(maxsize=8)
def _domain_lexicon(path):
    return TagLexicon.from_file(path, "domains")


def _domain(c, facts, settings):
    """Miền nghiệp vụ: đúng miền -> đạt; miền kề cận -> một phần; miền khác hoặc không có -> không rõ."""
    target = c.fields["domain"]
    lex = _domain_lexicon(settings.config_dir / settings.rerank.context.domains_file)
    domains = {e.domain for e in facts.experiences if e.domain}
    matched = [target] if target in domains else sorted(d for d in domains if lex.is_adjacent(d, target))
    status = "met" if target in matched else "partial" if matched else "unknown"
    span_ids = (b.span_id for e in facts.experiences if e.domain in matched for b in e.bullets
                if not b.has_negation and e.domain in lex.find(b.text_raw))
    return CriterionStatus(c.criterion_id, status, {"domain": target, "matched_domains": matched},
                           _evidence(span_ids))


def _major_matches(edu, majors, names) -> bool:
    """Ngành của CV đúng nhóm tin nhận, hoặc đúng tên ngành tin nêu ("Thiết kế đồ họa")."""
    if "any" in majors or edu.major_group in majors:
        return True
    own = strip_diacritics(normalize(getattr(edu, "major_raw", None)))
    return bool(own) and any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", own)
                             for name in (strip_diacritics(normalize(n)) for n in names) if name)


def _education(c, facts, targets, role_rel, reference_month):
    """Học vấn: lấy mục học vấn tốt nhất; JD cho "hoặc kinh nghiệm tương đương" thì số tháng đúng nghề có thể thay."""
    f = c.fields
    level, names = f.get("level"), f.get("major_names") or []
    majors = f.get("majors") or ([] if names else ["any"])
    rank = _DEGREES.get(level, 0)
    choices = []
    for edu in facts.education:
        if not (edu.level or edu.major_group or getattr(edu, "school_tags", None)
                or (names and getattr(edu, "major_raw", None))):
            continue
        # CV không ghi bậc ("Information Technology, PTIT") nhưng trường có trong schools.yaml (đều là đại học /
        # học viện) -> bậc đại học
        canonical = degree_level(edu.level) or ("bachelor" if getattr(edu, "school_tags", None) else None)
        actual = _DEGREES.get(canonical, 0)
        studying = getattr(edu, "status", None) == "studying"
        if rank and not actual:
            status = "unknown"
        elif actual < rank:
            status = "not_met"
        elif _major_matches(edu, majors, names):
            # đang học đúng bậc / ngành: chưa tốt nghiệp -> một phần (không phải "chưa thấy")
            status = "partial" if studying and rank else "met"
        else:
            # đủ bậc mà khác ngành, hoặc CV không ghi rõ ngành: mới đạt một phần yêu cầu
            status = "partial" if edu.major_group or rank else "unknown"
        choices.append((status, actual, canonical or edu.level, edu.major_group,
                        (studying, getattr(edu, "expected_end_ym", None))))
    status, _, actual_level, major_group, (studying, expected_end) = max(
        choices, key=lambda e: (STATUS_ORDER[e[0]], e[1]), default=("unknown", 0, None, None, (False, None)))
    value = {"level": actual_level, "major_group": major_group,
             "required_level": level, "majors": majors}
    if status == "partial" and not major_group and not studying:
        value["major_unclear"] = True      # đủ bậc học, chưa biết ngành
    if studying:
        value.update(studying=True, expected_end_ym=expected_end)
    evidence = []
    # equivalent_months có giá trị khi JD cho "hoặc kinh nghiệm tương đương"; None là không cho.
    threshold = f.get("equivalent_months")
    if threshold is not None and status != "met":
        result = weighted_months(facts.experiences, lambda e: e.period,
                                 lambda e: role_weight(e, targets, role_rel), reference_month=reference_month)
        value.update(months=result.months, threshold=threshold, has_undated=bool(result.undated))
        if result.months >= threshold:
            status = "met"
            value["equivalent"] = True
            evidence = _evidence(b.span_id for e in facts.experiences if role_weight(e, targets, role_rel)
                                 for b in e.bullets if not b.has_negation)
        elif status == "not_met" and (result.undated or not targets):
            status = "unknown"
    return CriterionStatus(c.criterion_id, status, value, evidence)


def _cert_names(certificates):
    """Tên chứng chỉ đã chuẩn hoá từ danh sách (chuỗi hoặc dict)."""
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
    # Có chứng chỉ KHÁC không chứng minh là không có chứng chỉ cần -> "không rõ" (cần xác minh), giống khi CV không
    # ghi gì. Nếu coi là "không đạt" thì ứng viên khai thêm thông tin lại bị phạt nặng hơn người không khai.
    status = "met" if matched else "unknown"
    return CriterionStatus(c.criterion_id, status, {"name": c.fields["name"], "matched": matched})


def _language(c, facts, lang_of=lambda concept_id: None):
    lang, threshold = c.fields["lang"], c.fields.get("cefr")
    best = max((l for l in facts.languages if l.lang == lang), key=lambda l: l.cefr, default=None)
    # điểm ngoại ngữ đã quy đổi sang CEFR (A1 = 1 .. C2 = 6) lúc nạp CV; làm tròn vì số thực đọc lại có sai số nhỏ
    cefr = round(best.cefr, 4) if best else None
    listed = cefr is None and any(lang_of(ev.concept_id) == lang for ev in facts.skill_evidence)
    if threshold is None:        # tin chỉ nêu ngoại ngữ, không đòi điểm: có điểm là đạt, chỉ ghi tên thì chưa rõ mức
        status = "met" if cefr is not None else "partial" if listed else "unknown"
    elif cefr is None:
        status = "unknown"
    elif cefr >= threshold:
        status = "met"
    else:
        status = "partial" if cefr >= threshold - 1 else "not_met"
    return CriterionStatus(c.criterion_id, status, {"lang": lang, "cefr": cefr, "threshold": threshold,
                                                    "text": best.text if best else None,
                                                    **({"level_unstated": True} if listed else {})})


def status_of_structured_criteria(criteria: list[Criterion], facts: CvFacts, *, settings, snapshot,
                                  reference_month: str, role_rel=None, skill_rel=None) -> dict[str, CriterionStatus]:
    """Trạng thái mọi tiêu chí có cấu trúc của một CV (bỏ qua trách nhiệm và chức danh)."""
    role_rel = role_rel if role_rel is not None else RoleGroupRelatedness.from_config(snapshot, settings.retrieve.role)
    skill_rel = skill_rel if skill_rel is not None else SkillRelations(snapshot)
    title_groups = {g["group"] for c in criteria if c.type == "title_level" for g in c.fields.get("target_groups", [])}
    targets = title_groups or {g for c in criteria if c.type == "experience_relevant" for g in c.fields["role_groups"]}
    jd_title = next((c.text_raw for c in criteria if c.type == "title_level"), None)
    tests_path = settings.pattern_path("language_tests")

    def lang_of(concept_id):
        """Mã ngôn ngữ nếu kỹ năng là một ngôn ngữ ("English" -> "en")."""
        skill = snapshot.skills.get(concept_id)
        return _language_tests(tests_path).lang_of(skill.name) if skill is not None and tests_path else None

    out = {}
    for c in criteria:
        if c.type == "skill_group":
            result = _skill_group(c, facts, skill_rel, settings.rerank.gate.informative_min_bullets, lang_of)
        elif c.type in _DURATION:
            result = _duration(c, facts, role_rel, reference_month, skill_rel, sorted(title_groups), jd_title)
        elif c.type == "domain":
            result = _domain(c, facts, settings)
        elif c.type == "education":
            result = _education(c, facts, targets, role_rel, reference_month)
        elif c.type == "certification":
            result = _cert(c, facts)
        elif c.type == "language":
            result = _language(c, facts, lang_of)
        else:
            continue
        out[c.criterion_id] = result
    _settle_language_alternatives(criteria, out)
    return out


def _settle_language_alternatives(criteria, statuses) -> None:
    """"TOEIC 900 hoặc JLPT N3": đạt một ngôn ngữ là đạt cả nhóm; các dòng cùng nhóm nhận trạng thái tốt nhất."""
    groups: dict[str, list] = {}
    for c in criteria:
        if c.type == "language" and c.fields.get("alt_group") and c.criterion_id in statuses:
            groups.setdefault(c.fields["alt_group"], []).append(c.criterion_id)
    for ids in groups.values():
        best = max((statuses[i] for i in ids), key=lambda s: STATUS_ORDER[s.status])
        for i in ids:
            if STATUS_ORDER[statuses[i].status] < STATUS_ORDER[best.status]:
                statuses[i] = CriterionStatus(i, best.status, best.value, best.evidence)
