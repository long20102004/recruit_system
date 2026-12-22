"""Phát hiện CV tiếng Việt gõ không dấu.

BERTScore rất nhạy với dấu: "thiết kế cơ sở dữ liệu" và "thiet ke co so du lieu" bị coi là khác nhau nhiều.
Vì vậy CV gõ không dấu được gắn cờ `no_diacritics`, và bước chấm điểm coi là thiếu dữ liệu phía CV thay vì
chấm điểm thấp (không phạt ứng viên chỉ vì cách gõ).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

_SYLLABLE_RE = re.compile(r"[^\W\d_]+", re.UNICODE)

# Từ tiếng Việt thường gặp, viết KHÔNG dấu: dùng để nhận ra tiếng Việt gõ không dấu.
_VN_NOACC = {
    "va", "cua", "cac", "trong", "nhung", "duoc", "khong", "nguoi", "lam", "viec", "cho", "voi",
    "mot", "nhieu", "phat", "trien", "kinh", "nghiem", "du", "an", "xay", "dung", "he", "thong",
    "quan", "ly", "thiet", "ke", "toi", "uu", "truy", "van", "du", "lieu", "nam", "thang", "cong",
    "ty", "tham", "gia", "nhom", "phan", "mem", "ung", "dung", "khach", "hang", "su", "dung",
    "hieu", "biet", "tot", "nghiep", "dai", "hoc", "chuyen", "nganh", "lap", "trinh", "vien",
    "giam", "thoi", "gian", "bang", "tai", "da", "co", "la", "nay", "theo", "tu", "den",
}
# Từ tiếng Anh thường gặp: để không nhầm CV tiếng Anh là "tiếng Việt không dấu".
_EN = {
    "the", "and", "of", "to", "in", "for", "with", "on", "a", "an", "is", "by", "using",
    "developed", "built", "designed", "implemented", "experience", "project", "team", "system",
    "data", "application", "years", "from", "as", "at", "this", "that", "worked", "responsible",
}


def _has_diacritic(word: str) -> bool:
    if "đ" in word or "Đ" in word:
        return True
    return any(unicodedata.combining(c) for c in unicodedata.normalize("NFD", word))


def syllables(texts: Iterable[str]) -> list[str]:
    """Mọi âm tiết (chuỗi chữ cái liền nhau), chữ thường."""
    result: list[str] = []
    for text in texts:
        if text:
            result.extend(m.group(0).lower() for m in _SYLLABLE_RE.finditer(text))
    return result


def diacritic_ratio(texts: Iterable[str]) -> float:
    """Tỉ lệ âm tiết có dấu trên tổng số âm tiết."""
    all_syllables = syllables(texts)
    if not all_syllables:
        return 0.0
    return sum(_has_diacritic(w) for w in all_syllables) / len(all_syllables)


def is_vietnamese(texts: Iterable[str], *, min_syllables: int = 20) -> bool:
    """CV viết bằng tiếng Việt (có dấu hoặc không dấu)?

    Có từ 5% âm tiết có dấu -> tiếng Việt. Nếu gần như không có dấu: số từ tiếng Việt thường gặp (dạng không dấu)
    phải nhiều hơn số từ tiếng Anh thường gặp và chiếm >= 15% số âm tiết.
    """
    all_syllables = syllables(texts)
    if len(all_syllables) < min_syllables:
        return False
    if sum(_has_diacritic(w) for w in all_syllables) / len(all_syllables) >= 0.05:
        return True
    vietnamese_words = sum(w in _VN_NOACC for w in all_syllables)
    english_words = sum(w in _EN for w in all_syllables)
    return vietnamese_words > english_words and vietnamese_words / len(all_syllables) >= 0.15


def no_diacritics(texts: Iterable[str], threshold: float = 0.05, *, min_syllables: int = 20) -> bool:
    """Cờ `no_diacritics`: CV tiếng Việt mà tỉ lệ âm tiết có dấu < threshold (mặc định 5%)."""
    texts = list(texts)
    if not is_vietnamese(texts, min_syllables=min_syllables):
        return False
    return diacritic_ratio(texts) < threshold
