"""Bước 7 (phần yêu cầu có cấu trúc): đọc một dòng yêu cầu thành tiêu chí có số liệu.

Ví dụ:
    "Tối thiểu 3 năm kinh nghiệm Java"          -> skill_duration   {concept_id: java, min_months: 36}
    "2 năm ở vị trí tương đương"                -> experience_relevant {role_groups: [nhóm của JD], min_months: 24}
    "2 năm kinh nghiệm làm việc trở lên"        -> experience_total {min_months: 24}
    "1 năm môi trường production"               -> context_duration {env_tag: production, min_months: 12}
    "TOEIC 550"                                 -> language
    "Có chứng chỉ AWS SAA"                      -> certification
    "Tốt nghiệp đại học CNTT"                   -> education
    "Kinh nghiệm trong lĩnh vực ngân hàng"      -> domain
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

from cvmatch.shared.text_tools.education_and_languages import (
    IT_MAJOR, certificate_name, language_requirements, lowest_degree_level,
)
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics
from cvmatch.shared.text_tools.pattern_lists import refers_to_jd_role
from cvmatch.stage1_prepare_documents.cv.step06_extract_profile import role_by_keywords
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext
from cvmatch.stage1_prepare_documents.jd.step05_read_requirements import MIN_YEARS_PATTERN, parse_year_span
from cvmatch.stage1_prepare_documents.jd.step07_role_groups import target_groups
from cvmatch.stage1_prepare_documents.jd.step07_text_patterns import (
    CERTIFICATE, CONTEXT_SUFFIX, DOMAIN_DIRECT, EDUCATION, EQUIVALENT, GERUND, OR_WORD, PREFERRED_PREFIX,
    RAW_SKILL, RELATED_MAJOR, ROLE_CUE, ROLE_TENURE, TAIL_SUFFIX, TENURE_INTRO, UPPER_BOUND, USES_TOOL,
)


def education_fields(folded: str, context: PrepContext) -> dict | None:
    """Yêu cầu học vấn -> {level, majors, equivalent_months}; dòng không nói về học vấn -> None."""
    level = lowest_degree_level(folded)      # JD nhận nhiều bậc -> bậc thấp nhất là đủ
    if not level and not EDUCATION.search(folded):
        return None
    majors = [name for name, pattern in (("it", IT_MAJOR), ("related", RELATED_MAJOR)) if pattern.search(folded)]
    equivalent = context.settings.rerank.education.equivalent_default_months if EQUIVALENT.search(folded) else None
    return {"level": level, "majors": majors or ["any"], "equivalent_months": equivalent}


def certification_fields(folded: str) -> dict | None:
    """Yêu cầu chứng chỉ -> {name, equivalents}; "AWS SAA hoặc tương đương" -> equivalents liệt kê các lựa chọn khác."""
    folded = PREFERRED_PREFIX.sub("", folded).rstrip(".")
    name = certificate_name(folded)
    if name == "aws solutions architect associate":
        return {"name": name, "equivalents": []}
    if not CERTIFICATE.search(folded):
        return None
    names = []
    for part in re.split(r"\b(?:or|hoac)\b|/", folded):
        if (name := certificate_name(part)) and name not in {"tuong duong", "equivalent"}:
            names.append(name)
    if not names:
        return None
    return {"name": names[0], "equivalents": list(dict.fromkeys(n for n in names[1:] if n != names[0]))}


@lru_cache(maxsize=8)
def _interchangeable_names(path: Path) -> tuple[tuple[str, ...], ...]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return tuple(tuple(normalize(name) for name in names) for names in data.values())


def interchangeable_groups(raw: str, concepts: list[str], context: PrepContext) -> list[list[str]]:
    """Gom các công nghệ thay thế được nhau trong một dòng số năm; công nghệ khác đứng riêng một nhóm.

    "1 năm ReactJS, VueJS, Angular" -> [[React, Vue.js, Angular]] (đủ năm với một là đạt);
    "3 năm Java, Spring Boot" -> [[Java], [Spring Boot]]; "MySQL và MongoDB" -> hai nhóm (JD nói rõ cần cả hai).
    Nhóm khai báo ở config/patterns/interchangeable_skills.yaml, không đoán theo dấu phẩy.
    """
    family_of = {}
    path = context.settings.config_dir / "patterns" / "interchangeable_skills.yaml"
    for number, names in enumerate(_interchangeable_names(path)):
        for name in names:
            if (skill_id := context.matcher.alias_to_skill.get(name)) is not None:
                family_of[skill_id] = number
    text = normalize(raw)
    matches = [m for m in context.matcher.find(text) if m.skill_id in concepts]
    both_required = {family_of.get(b.skill_id) for a, b in zip(matches, matches[1:])
                     if family_of.get(a.skill_id) == family_of.get(b.skill_id)
                     and re.fullmatch(r"\W*(?:và|and|cùng|&|\+)\W*", text[a.end:b.start] or " ")}
    groups: list[list[str]] = []
    index: dict[int, int] = {}
    for skill_id in concepts:
        family = family_of.get(skill_id)
        if family is None or family in both_required:
            groups.append([skill_id])
        elif family in index:
            groups[index[family]].append(skill_id)
        else:
            index[family] = len(groups)
            groups.append([skill_id])
    return groups


def duration_criteria(record: JdRecord, raw: str, folded: str, context: PrepContext, domains: list[str], tail: str,
                      months: dict) -> list[tuple[str, dict]]:
    """Dòng có số năm -> tiêu chí thời gian phù hợp: theo kỹ năng, theo bối cảnh, theo nghề, hay tổng số năm.

    `tail`: phần chữ sau số năm (đã bỏ dấu), vd "kinh nghiem lam viec voi java".
    `months`: {"min_months": ..., "max_months": ...}.
    """
    envs = context.helpers.lex.env.find(raw)
    concepts = context.matcher.find_ids(normalize(raw))
    role = context.lookup.parse_title(raw)[1]
    is_or = bool(OR_WORD.search(tail))
    uses_tool = bool(USES_TOOL.match(tail))
    # Bỏ cụm dẫn / cụm đuôi để còn lại tên kỹ năng hoặc nghề (kể cả tên không có trong KB)
    tail = TAIL_SUFFIX.sub("", TENURE_INTRO.sub("", tail)).strip()
    candidate = CONTEXT_SUFFIX.split(tail, maxsplit=1)[0]
    role = role or next((g for g in context.helpers.role_rel.groups
                         if re.search(rf"(?<!\w){re.escape(normalize(g))}(?!\w)", candidate)), None)
    if not role and not concepts:
        keyword, _ = role_by_keywords(candidate, context)
        role = keyword if keyword and (candidate == normalize(keyword) or ROLE_CUE.search(folded)) else None
    raw_term = None
    if not concepts and not role and not domains and candidate and RAW_SKILL.fullmatch(candidate):
        if not (context.helpers.lex.env.find(candidate) or ROLE_CUE.search(candidate) or GERUND.match(candidate)):
            exact = context.matcher.match_list_item(candidate)
            concepts = [m.skill_id for m in exact]
            if not concepts:
                raw_term = context.helpers.lex.symbols.apply(candidate)
    if (concepts and not envs and not uses_tool
            and all(context.snapshot.skills[skill_id].type == "concept" for skill_id in concepts)):
        # "3 năm Data Analytics", "2,5 năm kiểm thử phần mềm": đây là LĨNH VỰC, không phải công nghệ -> tính số năm
        # theo nghề (đếm theo nhóm nghề), không đếm câu nhắc đúng chữ đó
        keyword, _ = role_by_keywords(candidate, context)
        # ưu tiên nhóm nghề của chính JD: "kiểm thử phần mềm ... mobile" ở JD QA là năm QA, không phải Mobile
        groups = [g["group"] for g in record.target_groups] or [x for x in (role, keyword) if x][:1]
        if groups:
            return [("experience_relevant", dict(role_groups=groups, **months))]
    if len(concepts) > 1 and is_or:
        # "3+ years in Kubernetes or EKS": MỘT tiêu chí, đạt khi đủ tháng với BẤT KỲ lựa chọn nào
        skills = [{"concept_id": concepts[0], "raw_term": None, "any_of": list(concepts)}]
    else:
        skills = [{"concept_id": group[0], "raw_term": None, **({"any_of": group} if len(group) > 1 else {})}
                  for group in interchangeable_groups(raw, concepts, context)]
    skills = skills or [{"concept_id": None, "raw_term": raw_term}]
    if envs:
        return [("context_duration", dict(env_tag=env, **skill, **months)) for env in envs for skill in skills]
    if concepts or raw_term:
        return [("skill_duration", dict(**skill, **months)) for skill in skills]
    if role or tail or ROLE_CUE.search(folded):
        groups = [role] if role else [g["group"] for g in record.target_groups]
        if groups:
            return [("experience_relevant", dict(role_groups=groups, **months))]
    return [("experience_total", months)]


def structured_criteria(record: JdRecord, raw: str, context: PrepContext) -> list[tuple[str, dict]]:
    """Một dòng yêu cầu -> danh sách (loại tiêu chí, dữ liệu). Rỗng nếu dòng không có thông tin có cấu trúc."""
    normalized = normalize(raw)
    folded = strip_diacritics(normalized)
    span = parse_year_span(normalized, bare=True)
    if span and UPPER_BOUND.search(folded) and not MIN_YEARS_PATTERN.search(normalized):
        span = None          # "kinh nghiệm dưới 1,5 năm": mức trên, không phải mức tối thiểu
    if span:
        low, high, end = span
        months = {"min_months": round(low * 12), "max_months": round(high * 12) if high is not None else None}
        tail = normalized[end:].strip(" .,:")
        if role := ROLE_TENURE.fullmatch(tail):
            title = role[1] or role[2]
            # "ở vị trí tương đương" / "in a similar role": trỏ về chức danh của chính JD
            source = record.target_groups if refers_to_jd_role(title) else target_groups(title, [], context)
            groups = [g["group"] for g in source]
            return [("experience_relevant", dict(role_groups=groups, **months))]
    languages = language_requirements([raw], context.language_tests) if context.language_tests else []
    if languages:
        return [("language", {k: row[k] for k in ("lang", "cefr", "text")}) for row in languages]
    if fields := certification_fields(folded):
        return [("certification", fields)]
    if fields := education_fields(folded, context):
        return [("education", fields)]
    domains = context.helpers.lex.domains.find(raw)
    if domains and not re.search(r"\b(?:linh vuc|domain|industry)\b", folded):
        # Có tên miền nghiệp vụ nhưng không nói "lĩnh vực": chỉ nhận khi câu nói thẳng "kinh nghiệm <miền>"
        intro = DOMAIN_DIRECT.search(folded)
        tail = folded[intro.end():].strip(" .") if intro else ""
        has_context = re.search(r"\b(?:du an|san pham|cong ty|projects?|products?|company|sector|or|hoac)\b|/", tail)
        if not tail or (len(tail.split()) > 3 and not has_context):
            domains = []
    duration = duration_criteria(record, raw, folded, context, domains, strip_diacritics(tail), months) if span else []
    return [*duration, *(("domain", {"domain": d}) for d in domains)]
