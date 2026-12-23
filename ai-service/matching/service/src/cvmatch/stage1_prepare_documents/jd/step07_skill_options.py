"""Bước 7 (phần kỹ năng): tách một dòng thành các nhóm kỹ năng lựa chọn.

"Java hoặc Kotlin, Docker" -> hai nhóm: [Java, Kotlin] (đạt một là đủ) và [Docker].
Kỹ năng không có trong knowledge base vẫn được giữ dưới dạng `raw_term` (chữ gốc) nếu trông như tên công nghệ.
"""

from __future__ import annotations

from cvmatch.shared.knowledge_base.skill_matcher import Match
from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage1_prepare_documents.jd.jd_record import PrepContext
from cvmatch.stage1_prepare_documents.jd.step04_find_skills import option_groups
from cvmatch.stage1_prepare_documents.jd.step07_text_patterns import (
    NOT_A_SKILL, PREFERRED_PREFIX, RAW_SKILL, SKILL_INTRO, SKILL_SEPARATOR, SKILL_SUFFIX,
)


def skill_options(raw: str, context: PrepContext, *, explicit: bool):
    """Sinh ra (đoạn chữ của nhóm, [lựa chọn]) cho từng nhóm kỹ năng trong dòng.

    Mỗi lựa chọn là {"concept_id": mã KB} hoặc {"raw_term": chữ gốc}.
    `explicit=True`: dòng lấy từ danh sách kỹ năng recruiter nhập (mọi đoạn đều coi là tên kỹ năng);
    False: dòng yêu cầu tự do (chỉ nhận đoạn trông như tên công nghệ).
    """
    normalized = normalize(raw)
    matcher = context.matcher
    matches = matcher.match_list_item(normalized) if explicit else matcher.find(normalized)
    symbols = context.helpers.lex.symbols
    # Dấu "/" nằm trong tên công nghệ (CI/CD, TCP/IP) không phải dấu ngăn; các dấu "/" khác nghĩa là "hoặc".
    protected = [m.span() for m in symbols._re.finditer(normalized)] + [(m.start, m.end) for m in matches]
    bounds = [(m.start(), m.end()) for m in SKILL_SEPARATOR.finditer(normalized)
              if not any(a <= m.start() < b for a, b in protected)]
    candidates = list(matches)
    begin = 0
    # Mỗi đoạn giữa hai dấu ngăn: bỏ phần dẫn / phần đuôi, nếu trông như tên công nghệ thì thêm làm ứng viên
    for end, next_begin in [*bounds, (len(raw), len(raw))]:
        chunk = raw[begin:end].strip(" \t,;:()").rstrip(".")
        chunk = PREFERRED_PREFIX.sub("", chunk)
        chunk = SKILL_SUFFIX.sub("", SKILL_INTRO.sub("", chunk)).strip().rstrip(".")
        if chunk and not NOT_A_SKILL.match(chunk) and (explicit or RAW_SKILL.fullmatch(chunk)):
            position = raw.find(chunk, begin, end)
            overlaps_known = any(position < m.end and m.start < position + len(chunk) for m in matches)
            if position >= 0 and not overlaps_known:
                exact = matcher.match_list_item(chunk)
                term = exact[0].skill_id if exact else f"raw:{symbols.apply(chunk)}"
                candidates.append(Match(term, position, position + len(chunk), normalize(chunk)))
        begin = next_begin
    for group in option_groups(normalized, sorted(candidates, key=lambda m: m.start)):
        ids = dict.fromkeys(m.skill_id for m in group)
        yield raw[group[0].start:group[-1].end], [
            {"raw_term": skill_id[4:]} if skill_id.startswith("raw:") else {"concept_id": skill_id}
            for skill_id in ids
        ]
