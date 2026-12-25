"""Bước 4 của luồng JD: tìm kỹ năng và gán mã theo knowledge base.

- Mỗi mục trong `skills` -> mã kỹ năng (cùng quy tắc khớp với CV); giữ cờ bắt buộc; mức quan trọng -> trọng số
  (core 1,0 / medium 0,7 / minor 0,4; không ghi -> 1,0).
- Dò thêm các dòng `requirements` để bắt kỹ năng chưa có trong danh sách -> không bắt buộc, trọng số minor.
- Nhóm "A hoặc B" ("Java hoặc Kotlin", "MySQL/PostgreSQL"): các kỹ năng chung một `group_id`, đạt một là đủ.
- Không khớp tên nào trong KB -> kỹ năng lạ (chữ gốc vẫn nằm trong văn bản truy vấn để tìm theo nghĩa).
"""

from __future__ import annotations

import re

from cvmatch.shared.knowledge_base.skill_matcher import Match
from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage1_prepare_documents.jd.step01_check_and_normalize import skill_name
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, JdSkill, PrepContext

# Giữa hai kỹ năng liền nhau chỉ có các từ nối này -> nhóm "A hoặc B"
_OR_GAP_RE = re.compile(r"^\s*(?:/|\||hoặc|hay|or|hoặc là)\s*$")


def or_groups(text: str, matches: list[Match]) -> list[list[str]]:
    """Gom các kỹ năng đứng cạnh nhau, ngăn bởi '/', 'hoặc', 'or' thành nhóm (chỉ trả nhóm có từ 2 kỹ năng)."""
    groups = [list(dict.fromkeys(m.skill_id for m in group)) for group in option_groups(text, matches)]
    return [g for g in groups if len(g) > 1]


def option_groups(text: str, matches: list[Match]) -> list[list[Match]]:
    """Chia các kỹ năng tìm thấy thành nhóm lựa chọn (giữ vị trí để lấy lại đúng chữ gốc).

    "Java hoặc Kotlin, Docker" -> [[Java, Kotlin], [Docker]]
    """
    groups: list[list[Match]] = []
    for match in matches:
        if groups and _OR_GAP_RE.fullmatch(text[groups[-1][-1].end:match.start]):
            groups[-1].append(match)
        else:
            groups.append([match])
    return groups


def w_imp_of(importance: str | None, context: PrepContext) -> float:
    weights = context.settings.prep.w_imp
    return {"core": weights.core, "medium": weights.medium, "minor": weights.minor}.get(
        normalize(importance or ""), weights.default)


def find_jd_skills(record: JdRecord, context: PrepContext) -> JdRecord:
    matcher = context.matcher
    found: dict[str, JdSkill] = {}
    group_of: dict[str, int] = {}
    next_group = 1

    def assign_groups(groups: list[list[str]]) -> None:
        """Gán số nhóm; kỹ năng đã có nhóm thì cả nhóm mới nhập vào nhóm đó."""
        nonlocal next_group
        for group in groups:
            group_id = next((group_of[s] for s in group if s in group_of), None) or next_group
            if group_id == next_group:
                next_group += 1
            for skill_id in group:
                group_of.setdefault(skill_id, group_id)

    raw_skills = record.raw_json.get("skills") or []
    record.n_skill_items = len(raw_skills)
    for skill in raw_skills:
        name = skill_name(skill)
        required = skill.get("required", True) if isinstance(skill, dict) else True
        weight = w_imp_of(skill.get("importance") if isinstance(skill, dict) else None, context)
        matches = matcher.match_list_item(name)
        if not matches:
            record.unknown_skills.append((normalize(name).strip(" ,;."), f"jd skills: {name}"))
            continue
        assign_groups(or_groups(normalize(name), matches))
        for match in matches:
            current = found.get(match.skill_id)
            if current is None:
                found[match.skill_id] = JdSkill(skill_id=match.skill_id, required=bool(required), w_imp=weight,
                                                source="module1", raw_text=name)
            else:  # trùng trong danh sách -> lấy mức cao hơn
                current.required = current.required or bool(required)
                current.w_imp = max(current.w_imp, weight)

    for line in record.raw_json.get("requirements") or []:
        text = normalize(line)
        matches = matcher.find(text)
        assign_groups(or_groups(text, matches))
        for match in matches:
            if match.skill_id not in found:
                found[match.skill_id] = JdSkill(skill_id=match.skill_id, required=False,
                                                w_imp=context.settings.prep.w_imp.minor, source="requirements",
                                                raw_text=line)

    for skill_id, jd_skill in found.items():
        jd_skill.group_id = group_of.get(skill_id)
    record.skills_found = list(found.values())
    record.unknown_skills = list(dict(record.unknown_skills).items())  # bỏ trùng, giữ thứ tự
    return record
