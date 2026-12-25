"""Tra chức danh -> nhóm nghề, từ cấp bậc -> số cấp, tên ngành học -> nhóm ngành.

"Senior Java Developer" = chức danh gốc "java developer" + từ cấp bậc "senior": hai phần được tra riêng.
    parse_title("Senior Java Developer") -> (3, "Backend", "java developer")
"""

from __future__ import annotations

import re

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics

# phần trong ngoặc tròn / vuông, vd "Developer (Remote)"
_PAREN_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")
# ký tự thừa ở hai đầu chức danh sau khi bỏ từ cấp bậc
# Chức danh ghi nhiều vai trò / nhiều cấp: "Intern, Leader", "Fresher/Intern", "Intern -> Junior"
_ROLE_LIST_RE = re.compile(r"[,;/|→>]")
_EDGE = " \t-–—|/,;:.()[]"


def _alias_regex(aliases) -> re.Pattern | None:
    """Regex khớp trọn từ một trong các tên; tên dài đứng trước để được ưu tiên."""
    forms = sorted({a for a in aliases if a}, key=len, reverse=True)
    if not forms:
        return None
    return re.compile(r"(?<!\w)(" + "|".join(re.escape(a) for a in forms) + r")(?!\w)")


def _singular(text: str) -> str:
    """Bỏ "s" số nhiều ở cuối mỗi từ dài: "management information systems" -> "management information system"."""
    return re.sub(r"\b(\w{4,}[^\Ws])s\b", r"\1", text)


# "Java Intern" bỏ từ cấp bậc còn "java", không có trong bảng chức danh (bảng ghi chức danh đầy đủ)
# -> thử thêm đuôi "java developer", "java engineer".
FALLBACK_SUFFIXES = ("developer", "engineer")


class TitleLookup:
    def __init__(self, snapshot: KBSnapshot, *, fallback: bool = False):
        self.fallback = fallback
        self.level_map = dict(snapshot.level_map)
        self.title_map = dict(snapshot.title_map)
        self.major_map = dict(snapshot.major_map)
        # cho phép khớp cả dạng không dấu của tên (CV gõ không dấu)
        for table in (self.level_map, self.title_map, self.major_map):
            for alias, value in list(table.items()):
                table.setdefault(strip_diacritics(alias), value)
        self._level_re = _alias_regex(self.level_map)
        self._title_re = _alias_regex(self.title_map)
        self._major_re = _alias_regex(self.major_map)
        self._singular_majors = {_singular(alias): value for alias, value in self.major_map.items()}
        self._singular_major_re = _alias_regex(self._singular_majors)

    # ----------------------------------------------------------------- cấp bậc

    def split_title(self, title: str | None) -> tuple[int | None, str]:
        """-> (số cấp hoặc None, chức danh gốc đã bỏ từ cấp bậc).

        Nhiều từ cấp bậc (vd "Senior/Lead") -> lấy cấp cao nhất. Riêng "Thực tập sinh Frontend - LEADER" (làm nhóm
        trưởng của nhóm thực tập) vẫn là thực tập; chức danh liệt kê nhiều vai trò ("SEO Intern, SEO Leader") thì không.
        """
        text = normalize(title)
        if not text:
            return None, ""
        ranks: list[int] = []
        if self._level_re is not None:
            ranks = [self.level_map[m.group(1)] for m in self._level_re.finditer(text)]
            text = self._level_re.sub(" ", text)
        base = re.sub(r"\s+", " ", text).strip(_EDGE)
        base = re.sub(r"\(\s*\)", "", base).strip(_EDGE)
        if 0 in ranks and not _ROLE_LIST_RE.search(normalize(title)):
            return 0, base
        return (max(ranks) if ranks else None), base

    # ----------------------------------------------------------------- nhóm nghề

    def role_group_of(self, base_title: str | None) -> str | None:
        """Chức danh (đã bỏ cấp bậc) -> nhóm nghề; không tra được -> None.

        Thử lần lượt: nguyên chuỗi -> bỏ phần trong ngoặc -> tên dài nhất nằm trong chuỗi -> thêm đuôi developer.
        """
        text = normalize(base_title).strip(_EDGE)
        if not text:
            return None
        for candidate in (text, _PAREN_RE.sub(" ", text).strip(_EDGE)):
            candidate = re.sub(r"\s+", " ", candidate)
            if candidate in self.title_map:
                return self.title_map[candidate]
        if self._title_re is not None:
            match = self._title_re.search(text)
            if match:
                return self.title_map[match.group(1)]
        if self.fallback and len(text.split()) <= 3:   # chức danh ngắn còn lại sau khi bỏ cấp bậc (vd "java")
            for suffix in FALLBACK_SUFFIXES:
                if (candidate := f"{text} {suffix}") in self.title_map:
                    return self.title_map[candidate]
        return None

    def parse_title(self, title: str | None) -> tuple[int | None, str | None, str]:
        """-> (số cấp, nhóm nghề, chức danh gốc)."""
        level, base = self.split_title(title)
        return level, self.role_group_of(base), base

    # ----------------------------------------------------------------- ngành học

    def major_group_of(self, major: str | None) -> str | None:
        """Tên ngành -> "it" | "related" | "other"; không tra được -> None."""
        text = normalize(major).strip(_EDGE)
        if not text:
            return None
        if text in self.major_map:
            return self.major_map[text]
        if self._major_re is not None:
            match = self._major_re.search(text)
            if match:
                return self.major_map[match.group(1)]
        if self._singular_major_re is not None:      # KB ghi "... Systems", CV ghi "... System"
            match = self._singular_major_re.search(_singular(text))
            if match:
                return self._singular_majors[match.group(1)]
        return None
