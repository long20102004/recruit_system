"""B4. Gan ma ky nang JD (thiet ke 05 B4).

- Phan tu `skills` -> skill_id (cung quy tac khop A5); giu `required`; `importance` -> `w_imp`
  (core 1,0 / medium 0,7 / minor 0,4; thieu -> 1,0).
- Do them `requirements` de bat ky nang Module 1 bo sot -> `required = false`, `w_imp = minor`,
  `source = requirements`.
- Nhom "A hoac B" ("Java hoặc Kotlin", "MySQL/PostgreSQL"): cac ky nang chung `group_id`.
- Khong khop alias nao -> unknown_skill (chu goc van nam trong query_text cho BM25 / dense).
"""

from __future__ import annotations

import re

from cvmatch.shared.knowledge_base.skill_matcher import Match
from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage1_prepare_documents.jd.step01_check_and_normalize import skill_name
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, JdSkill, PrepContext

# Chi co cac tu noi nay giua hai ky nang lien tiep -> nhom "A hoac B"
_OR_GAP_RE = re.compile(r"^\s*(?:/|\||hoặc|hay|or|hoặc là)\s*$")


def or_groups(text: str, matches: list[Match]) -> list[list[str]]:
    """Gom cac ky nang dung canh nhau, ngan cach boi '/', 'hoặc', 'or' thanh nhom."""
    groups = [list(dict.fromkeys(m.skill_id for m in group)) for group in option_groups(text, matches)]
    return [g for g in groups if len(g) > 1]


def option_groups(text: str, matches: list[Match]) -> list[list[Match]]:
    """Nhom AND/OR giu offset de JD v2 lay dung ve van ban goc."""
    groups: list[list[Match]] = []
    for m in matches:
        if groups and _OR_GAP_RE.fullmatch(text[groups[-1][-1].end:m.start]):
            groups[-1].append(m)
        else:
            groups.append([m])
    return groups


def w_imp_of(importance: str | None, context: PrepContext) -> float:
    w = context.settings.prep.w_imp
    return {"core": w.core, "medium": w.medium, "minor": w.minor}.get(normalize(importance or ""), w.default)


def find_jd_skills(record: JdRecord, context: PrepContext) -> JdRecord:
    m = context.matcher
    found: dict[str, JdSkill] = {}
    group_of: dict[str, int] = {}
    next_group = 1

    def assign_groups(groups: list[list[str]]) -> None:
        nonlocal next_group
        for g in groups:
            gid = next((group_of[s] for s in g if s in group_of), None) or next_group
            if gid == next_group:
                next_group += 1
            for s in g:
                group_of.setdefault(s, gid)

    raw_skills = record.raw_json.get("skills") or []
    record.n_skill_items = len(raw_skills)
    for s in raw_skills:
        name = skill_name(s)
        required = s.get("required", True) if isinstance(s, dict) else True
        w = w_imp_of(s.get("importance") if isinstance(s, dict) else None, context)
        matches = m.match_list_item(name)
        if not matches:
            record.unknown_skills.append((normalize(name).strip(" ,;."), f"jd skills: {name}"))
            continue
        assign_groups(or_groups(normalize(name), matches))
        for mt in matches:
            cur = found.get(mt.skill_id)
            if cur is None:
                found[mt.skill_id] = JdSkill(skill_id=mt.skill_id, required=bool(required), w_imp=w,
                                             source="module1", raw_text=name)
            else:  # trung trong skills -> lay muc cao hon
                cur.required = cur.required or bool(required)
                cur.w_imp = max(cur.w_imp, w)

    for line in record.raw_json.get("requirements") or []:
        text = normalize(line)
        matches = m.find(text)
        assign_groups(or_groups(text, matches))
        for mt in matches:
            if mt.skill_id not in found:
                found[mt.skill_id] = JdSkill(skill_id=mt.skill_id, required=False,
                                             w_imp=context.settings.prep.w_imp.minor, source="requirements",
                                             raw_text=line)

    for sid, js in found.items():
        js.group_id = group_of.get(sid)
    record.skills_found = list(found.values())
    record.unknown_skills = list(dict(record.unknown_skills).items())  # bo trung, giu thu tu
    return record
