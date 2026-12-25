"""Danh sách cụm từ mẫu dùng để nhận diện: phủ định ("chưa từng"), học tập ("bài tập lớn"), trách nhiệm chung
chung ("làm việc nhóm"), câu nghi chèn lệnh cho AI. Mỗi file trong `config/patterns/` ghi một cụm mỗi dòng,
dòng bắt đầu bằng `#` là chú thích.

So khớp trên văn bản đã `normalize`, khớp trọn từ, nhận cả dạng có dấu và không dấu.
"""

from __future__ import annotations

import re
from pathlib import Path

from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics


def read_pattern_file(path: str | Path) -> list[str]:
    patterns = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            patterns.append(normalize(line))
    return patterns


class PatternList:
    def __init__(self, patterns: list[str]):
        self.patterns = patterns
        # mỗi cụm có hai dạng: có dấu và không dấu; cụm dài đứng trước để được ưu tiên
        forms = sorted({form for p in patterns for form in (p, strip_diacritics(p))}, key=len, reverse=True)
        self._re = (
            re.compile(r"(?<!\w)(?:" + "|".join(re.escape(f) for f in forms) + r")(?!\w)")
            if forms else None
        )

    def search(self, text: str) -> str | None:
        """Trả về cụm mẫu khớp đầu tiên, hoặc None."""
        if self._re is None or not text:
            return None
        match = self._re.search(normalize(text))
        return match.group(0) if match else None

    def __contains__(self, text: str) -> bool:
        return self.search(text) is not None


def negates_use(text: str, patterns: PatternList) -> bool:
    """Phủ định việc sử dụng ở đầu câu, tránh khớp 'loại bỏ mã không dùng'."""
    return text in patterns or bool(re.match(
        r"^(?:toi\s+)?(?:chua|khong)\s+(?:su\s+)?dung\s+\w",
        strip_diacritics(normalize(text))))


class Patterns:
    def __init__(self, negation: PatternList, coursework: PatternList, generic_resp: PatternList,
                 injection: PatternList):
        self.negation = negation
        self.coursework = coursework
        self.generic_resp = generic_resp
        self.injection = injection

    @classmethod
    def from_config(cls, settings) -> "Patterns":
        return cls(**{name: PatternList(read_pattern_file(settings.pattern_path(name)))
                      for name in ("negation", "coursework", "generic_resp", "injection")})

    def has_negation(self, text: str) -> bool:
        return negates_use(text, self.negation)

    def is_coursework(self, text: str) -> bool:
        return text in self.coursework

    def is_generic_resp(self, text: str) -> bool:
        return text in self.generic_resp

    def suspected_injection(self, text: str) -> bool:
        return text in self.injection


_REFERENTIAL_ROLE = re.compile(
    r"(?<!\w)(?:tuong duong|tuong tu|lien quan|equivalent|similar|same|comparable|relevant)(?!\w)")


def refers_to_jd_role(text: str) -> bool:
    """Dòng yêu cầu chỉ nói "vị trí tương đương" mà không ghi tên vai trò, tức là trỏ về chức danh của chính JD.

    Vd "2 năm ở vị trí tương đương", "experience in a similar role".
    """
    return bool(_REFERENTIAL_ROLE.search(strip_diacritics(normalize(text or ""))))
