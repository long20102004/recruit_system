"""Bước 7 (phần nhóm nghề): JD đang tuyển nhóm nghề nào (Backend, Frontend, DevOps...).

Ưu tiên tra chức danh trong knowledge base; chỉ dùng từ khoá khi chức danh không tra được. Một JD có thể có hai nhóm
(JD "lai"), vd "ML Platform Engineer" vừa DevOps (chức danh) vừa AI/ML (từ khoá).
"""

from __future__ import annotations

import re

from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage1_prepare_documents.cv.step06_extract_profile import role_by_keywords
from cvmatch.stage1_prepare_documents.jd.jd_record import PrepContext
from cvmatch.stage1_prepare_documents.jd.step07_text_patterns import fold

_PRODUCT_GROUPS = {"Backend", "Frontend", "Fullstack", "Mobile", "Data", "AI/ML", "DevOps", "Embedded", "Game"}


def title_group(title: str, context: PrepContext) -> tuple[str | None, float]:
    """Nhóm nghề từ chức danh -> (nhóm, độ tin) hoặc (None, 0).

    Thử lần lượt: nguyên chức danh -> thay gạch nối bằng khoảng trắng -> bỏ một cụm bổ nghĩa ở giữa
    ("Senior Java Payment Developer" -> "java developer"), chỉ nhận khi ra đúng một nhóm.
    """
    lookup = context.lookup
    if context.roles is not None and (group := context.roles.by_title(title).group):
        return group, 1.0      # bảng KB + bảng bổ sung, chức danh đã chuẩn hoá (cùng cách xếp nhóm của CV)
    if group := lookup.parse_title(title)[1]:
        return group, 1.0
    spaced = re.sub(r"(?<=\w)[_‐‑–—-](?=\w)", " ", title)
    if group := lookup.parse_title(spaced)[1]:
        return group, 1.0
    _, base = lookup.split_title(re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", spaced))
    words = fold(base).split()
    # bỏ một cụm 1-3 từ ở giữa (giữ từ đầu và từ cuối), xem phần còn lại có phải chức danh trong KB không
    groups = {lookup.title_map[alias] for start in range(1, len(words) - 1)
              for end in range(start + 1, min(len(words), start + 4))
              if (alias := " ".join(words[:start] + words[end:])) in lookup.title_map}
    return (groups.pop(), 0.8) if len(groups) == 1 else (None, 0.0)


def target_groups(title: str, lines: list[str], context: PrepContext) -> list[dict]:
    """Các nhóm nghề JD tuyển: [{"group": ..., "conf": ...}].

    Chức danh ghép nêu rõ nhiều nghề được ưu tiên hơn suy đoán từ từ khoá.
    """
    if context.roles is not None:
        explicit = context.roles.groups_in_title(re.sub(r"\bkiêm\b", "và", title, flags=re.I))
        if explicit:
            return [{"group": g, "conf": 1.0} for g in explicit]
    group, title_confidence = title_group(title, context)
    if group and group not in _PRODUCT_GROUPS:
        return [{"group": group, "conf": title_confidence}]
    body = [normalize(line) for line in lines]
    body_keyword, body_confidence = role_by_keywords(" ".join(body), context)
    if group:
        groups = [{"group": group, "conf": title_confidence}]
        # chức danh lai ("ML Platform Engineer" -> chức danh DevOps, từ khoá AI/ML) -> thêm nhóm từ khoá
        title_keyword, _ = role_by_keywords(normalize(title), context)
        if title_keyword in _PRODUCT_GROUPS and title_keyword != group:
            groups.append({"group": title_keyword, "conf": 0.8})
            return groups
        if body_keyword in _PRODUCT_GROUPS and body_keyword != group and body_confidence >= 0.5:
            votes = sum(role_by_keywords(line, context)[0] == body_keyword for line in body)
            if votes >= 2 and votes * 2 > len(body):      # ít nhất 2 dòng và quá nửa số dòng
                groups.append({"group": body_keyword, "conf": body_confidence})
        return groups

    title_text = normalize(title)
    # từ khoá trong chính chức danh mạnh hơn phần thân JD; thân JD khác nhóm -> nhóm phụ (JD lai)
    title_keyword, title_confidence = role_by_keywords(title_text, context)
    if title_keyword:
        groups = [{"group": title_keyword, "conf": title_confidence}]
        if body_keyword and body_keyword != title_keyword and body_confidence >= 0.5:
            groups.append({"group": body_keyword, "conf": body_confidence})
        return groups
    keyword, confidence = role_by_keywords(" ".join([title_text, *body]), context)
    if keyword and confidence >= 0.5:
        return [{"group": keyword, "conf": confidence}]
    if body_keyword and body_confidence >= 0.5:
        return [{"group": body_keyword, "conf": body_confidence}]
    return []
