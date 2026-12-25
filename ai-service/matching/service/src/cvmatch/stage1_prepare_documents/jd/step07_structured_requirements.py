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
    IT_MAJOR, _DEGREES, certificate_name, education_major_group, language_requirements, lowest_degree_level,
)
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics
from cvmatch.shared.text_tools.pattern_lists import refers_to_jd_role
from cvmatch.stage1_prepare_documents.cv.step06_extract_profile import role_by_keywords
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext
from cvmatch.stage1_prepare_documents.jd.step05_read_requirements import parse_year_span
from cvmatch.stage1_prepare_documents.jd.step07_role_groups import target_groups
from cvmatch.stage1_prepare_documents.jd.step07_text_patterns import (
    CERTIFICATE, CONTEXT_SUFFIX, DOMAIN_DIRECT, DOMAIN_INTEREST, EDUCATION, EQUIVALENT, GERUND, OR_WORD, PREFERRED_PREFIX,
    RAW_SKILL, RELATED_MAJOR, ROLE_CUE, ROLE_TENURE, SIMILAR, TAIL_SUFFIX, TENURE_INTRO, USES_TOOL,
)


_DEGREE = re.compile(rf"\b(?:{'|'.join(_DEGREES.values())}|degrees?)\b")
_MAJOR_LEAD = re.compile(r"\b(?:(?:cac )?(?:chuyen )?nganh|majors? in|degrees? in)\b")


def _major_names(normalized: str, folded: str, context: PrepContext) -> list[str]:
    """Tìm ranh giới trên bản bỏ dấu, lấy tên ngành trên bản còn dấu."""
    lead = _MAJOR_LEAD.search(folded)
    degree = _DEGREE.search(folded)
    # "Đại học CNTT hoặc ngành liên quan": tên thật đứng trước chữ "ngành".
    if lead and not re.match(r"\s*(?:co )?lien quan\b", folded[lead.end():]):
        start = lead.end()
    elif degree and not (context.schools and context.schools.tags(normalized, expand_groups=False)):
        start = degree.end()
    else:
        return []
    names = []
    # Dừng ở phần bổ sung về trường, điểm hoặc kinh nghiệm.
    body = re.split(r";|\.\s|\b(?:tại|gpa|kinh nghiệm|experience|from)\b", normalized[start:], 1)[0]
    for part in re.split(r"[,/|]|\b(?:hoặc|hoac|or)\b", body):
        part = part.strip(" .:()-")
        plain = strip_diacritics(part)
        while prefix := _DEGREE.match(plain) or _MAJOR_LEAD.match(plain) or re.match(
                r"(?:in|ve|tro len|chinh quy)\b", plain):
            part = part[prefix.end():].lstrip(" :.-")
            plain = strip_diacritics(part)
        if not part or re.match(r"(?:loai|uu tien|above|higher|cao hon)\b", plain):
            continue
        tail = re.search(r"\b(?:(?:va )?(?:cac )?(?:chuyen )?(?:nganh )?(?:co )?lien quan|"
                         r"(?:and )?(?:a )?(?:closely )?related|(?:is )?(?:preferred|required)|"
                         r"tro len|tuong duong|equivalent)\b", plain)
        name = part[:tail.start()].strip() if tail else part
        if name and name not in names:
            names.append(name)
    return names


def education_fields(normalized: str, context: PrepContext) -> dict | None:
    """Yêu cầu học vấn, giữ cả nhóm ngành và tên ngành được nêu rõ."""
    folded = strip_diacritics(normalized)
    level = lowest_degree_level(folded)      # JD nhận nhiều bậc -> bậc thấp nhất là đủ
    if not level and not EDUCATION.search(folded) and not _MAJOR_LEAD.match(folded):
        return None
    majors = [name for name, pattern in (("it", IT_MAJOR), ("related", RELATED_MAJOR)) if pattern.search(folded)]
    names = _major_names(normalized, folded, context)
    # ngành nêu đích danh ("Điện tử viễn thông") được tra nhóm bằng đúng bảng ngành dùng cho CV
    groups = {education_major_group(name, context.lookup) for name in names}
    replaceable = bool(EQUIVALENT.search(folded))
    if not replaceable and SIMILAR.search(folded):
        if majors or names:
            groups |= {"related"} if "it" in {*majors, *groups} else set()      # nhóm "related" = gần CNTT
        else:
            replaceable = True
    majors += [g for g in ("it", "related") if g in groups and g not in majors]
    equivalent = context.settings.rerank.education.equivalent_default_months if replaceable else None
    fields = {"level": level, "majors": majors, "equivalent_months": equivalent}
    if names:
        fields["major_names"] = names
    elif not majors:
        fields["majors"] = ["any"]
    return fields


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
    text = normalize(raw)
    matches = context.matcher.find(text)
    concepts = list(dict.fromkeys(m.skill_id for m in matches))
    role = context.lookup.parse_title(raw)[1]
    # Dấu "/" bên trong tên kỹ năng không nối hai lựa chọn.
    is_or = any(OR_WORD.search(strip_diacritics(text[a.end:b.start])) for a, b in zip(matches, matches[1:]))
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


def language_fields(raw: str, context: PrepContext, line_id: str) -> list[dict]:
    """Mã nhóm thay thế chỉ có nghĩa trong một dòng."""
    rows = language_requirements([raw], context.language_tests) if context.language_tests else []
    for row in rows:
        if "alt" in row:
            row["alt_group"] = f"{line_id}:{row.pop('alt')}"
    return rows


def structured_criteria(record: JdRecord, raw: str, context: PrepContext, line_id: str = "") -> list[tuple[str, dict]]:
    """Một dòng yêu cầu -> danh sách (loại tiêu chí, dữ liệu). Rỗng nếu dòng không có thông tin có cấu trúc."""
    normalized = normalize(raw)
    folded = strip_diacritics(normalized)
    span = parse_year_span(normalized, bare=True)
    if span:
        low, high, end = span
        months = {"min_months": round(low * 12), "max_months": round(high * 12) if high is not None else None}
        tail = raw[end:].strip(" .,:")
        if role := ROLE_TENURE.fullmatch(tail):
            title = role[1] or role[2]
            # "ở vị trí tương đương" / "in a similar role": trỏ về chức danh của chính JD
            same = refers_to_jd_role(title) or normalize(title) == normalize(record.raw_json["title"])
            source = record.target_groups if same else target_groups(title, [], context)
            groups = [g["group"] for g in source]
            fields = dict(role_groups=groups, **months)
            if not same:
                fields["title"] = title
            return [("experience_relevant", fields)]
        tail = normalized[end:].strip(" .,:")
    if languages := language_fields(raw, context, line_id):
        return [("language", row) for row in languages]
    if fields := certification_fields(folded):
        return [("certification", fields)]
    if fields := education_fields(normalized, context):
        return [("education", fields)]
    domain_text = DOMAIN_INTEREST.sub("", folded)
    domains = context.helpers.lex.domains.find(domain_text)
    if domains and not re.search(r"\b(?:linh vuc|domain|industry)\b", domain_text):
        # Có tên miền nghiệp vụ nhưng không nói "lĩnh vực": chỉ nhận khi câu nói thẳng "kinh nghiệm <miền>"
        intro = DOMAIN_DIRECT.search(domain_text)
        after = domain_text[intro.end():].strip(" .") if intro else ""
        has_context = re.search(r"\b(?:du an|san pham|cong ty|projects?|products?|company|sector|or|hoac)\b|/", after)
        if not after or (len(after.split()) > 3 and not has_context):
            domains = []
    duration = duration_criteria(record, raw, folded, context, domains, strip_diacritics(tail), months) if span else []
    return [*duration, *(("domain", {"domain": d}) for d in domains)]
