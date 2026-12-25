"""Chuẩn hoá văn bản, dùng chung cho CV, JD và tên gọi trong knowledge base.

Các bước:
    (1) chuẩn hoá Unicode NFC (cùng một chữ "ệ" có thể được gõ bằng nhiều cách mã hoá khác nhau),
    (2) chữ thường,
    (3) bỏ ký tự trang trí (•, ★, ➤...) và gộp khoảng trắng,
    (4) KHÔNG xoá `#`, `+`, `.`, `/` vì chúng là một phần tên công nghệ: `c#`, `c++`, `.net`, `node.js`, `ci/cd`.

- `to_raw`    = bước 1 + 3: giữ dấu, giữ chữ hoa / thường. Dùng làm văn bản gốc cho BERTScore.
- `normalize` = bước 1 + 2 + 3: dùng để so khớp từ.
CV, JD và knowledge base PHẢI dùng cùng các hàm này; khác hàm là so khớp bị lệch.

File này còn có: chuẩn hoá địa điểm (`normalize_location`) và đọc ngày tháng (`parse_ym`).
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

# Ký tự trang trí hay gặp trong CV / JD (chấm tròn, sao, mũi tên, ô vuông...). Không gồm '-', '*', '+' vì chúng có
# thể là nội dung ("c++", dấu "-" trong khoảng ngày); dấu gạch đầu dòng do bước tách gạch đầu dòng xử lý.
_DECOR = "•●○◦▪▫■□◆◇❖★☆✓✔✗✘➢➤►▶▸▹‣∙⁃➔→⇒※"
_DECOR_RE = re.compile(f"[{re.escape(_DECOR)}]")
# Ký tự vô hình (khoảng trắng độ rộng 0, gạch nối mềm...)

_INVISIBLE_RE = re.compile("[​‌‍⁠﻿­]")
# Các loại khoảng trắng (tab, khoảng trắng không ngắt dòng, khoảng trắng toàn khổ...)
_SPACE_RE = re.compile(r"[ \t  -   　]+")


def _clean_lines(text: str, keep_newlines: bool) -> str:
    """Bỏ ký tự vô hình và trang trí, gộp khoảng trắng, bỏ dòng trống."""
    text = _INVISIBLE_RE.sub("", text)
    text = _DECOR_RE.sub(" ", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_SPACE_RE.sub(" ", line).strip() for line in text.split("\n")]
    lines = [line for line in lines if line]
    return ("\n" if keep_newlines else " ").join(lines)


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def to_raw(text: str | None, *, keep_newlines: bool = True) -> str:
    """Bước 1 + 3: NFC, bỏ ký tự trang trí, gộp khoảng trắng. Giữ dấu, giữ chữ hoa / thường.

    `keep_newlines=True` giữ xuống dòng để bước sau còn tách được đoạn văn thành từng gạch đầu dòng.
    """
    if not text:
        return ""
    return _clean_lines(nfc(text), keep_newlines)


def normalize(text: str | None, *, keep_newlines: bool = False) -> str:
    """Bước 1 + 2 + 3: NFC, chữ thường, bỏ trang trí, gộp khoảng trắng.

    normalize("  • Lập trình  C++ / Node.JS ") -> "lập trình c++ / node.js"
    """
    if not text:
        return ""
    # lower() có thể sinh ký tự tổ hợp (vd 'İ') -> chuẩn hoá NFC thêm một lần
    return nfc(_clean_lines(nfc(text), keep_newlines).lower())


def strip_diacritics(text: str) -> str:
    """Bỏ dấu tiếng Việt: 'lập_trình_viên' -> 'lap_trinh_vien', 'đ' -> 'd'."""
    text = text.replace("đ", "d").replace("Đ", "D")
    # NFD tách chữ có dấu thành chữ gốc + dấu riêng ("ệ" -> "e" + dấu mũ + dấu nặng), rồi bỏ các dấu riêng đó
    decomposed = unicodedata.normalize("NFD", text)
    return unicodedata.normalize("NFC", "".join(c for c in decomposed if not unicodedata.combining(c)))


# --------------------------------------------------------------------------- địa điểm


class LocationNormalizer:
    """Tên địa điểm -> mã tỉnh / thành (bảng ở `config/patterns/locations.yaml`).

    Khớp cả dạng có dấu và không dấu; ưu tiên khớp nguyên chuỗi, sau đó tới tên dài nhất nằm trong chuỗi.
    normalize_location("Q.1, TP Hồ Chí Minh") -> "ho_chi_minh"
    """

    def __init__(self, mapping: dict[str, list[str]]):
        alias_to_code: dict[str, str] = {}
        for code, aliases in mapping.items():
            for alias in [code.replace("_", " "), *aliases]:
                normalized = normalize(alias)
                for form in {normalized, strip_diacritics(normalized)}:
                    alias_to_code.setdefault(form, code)
        self._exact = alias_to_code
        ordered = sorted(alias_to_code, key=len, reverse=True)
        self._re = re.compile(r"(?<!\w)(" + "|".join(re.escape(a) for a in ordered) + r")(?!\w)")

    @classmethod
    def from_file(cls, path: str | Path) -> "LocationNormalizer":
        with Path(path).open(encoding="utf-8") as f:
            return cls(yaml.safe_load(f))

    def __call__(self, text: str | None) -> str | None:
        if not text:
            return None
        normalized = normalize(text)
        for form in (normalized, strip_diacritics(normalized)):
            if form in self._exact:
                return self._exact[form]
        for form in (normalized, strip_diacritics(normalized)):
            match = self._re.search(form)
            if match:
                return self._exact[match.group(1)]
        return None


@lru_cache(maxsize=4)
def _default_location_normalizer(path: str) -> LocationNormalizer:
    return LocationNormalizer.from_file(path)


def normalize_location(s: str | None, path: str | Path | None = None) -> str | None:
    """Chuẩn hoá địa điểm bằng file locations.yaml của cấu hình đang chạy."""
    if path is None:
        from cvmatch.shared.settings import get_settings

        path = get_settings().pattern_path("locations")
    return _default_location_normalizer(str(path))(s)


# --------------------------------------------------------------------------- ngày tháng

_MONTHS_EN = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_PRESENT = {"hiện tại", "hien tai", "nay", "đến nay", "den nay", "present", "now", "current",
            "today", "hiện nay", "hien nay", "ongoing"}

_Y = r"(?P<y>(?:19|20)\d{2})"
_M = r"(?P<m>0?[1-9]|1[0-2])"
_YM_PATTERNS = [
    re.compile(rf"^{_Y}\s*[-/.]\s*{_M}$"),                               # 2022-03, 2022/3
    re.compile(rf"^{_M}\s*[-/.]\s*{_Y}$"),                               # 03/2022, 3-2022
    re.compile(rf"^(?:tháng|thang|thg|th|t)\.?\s*{_M}\s*(?:[-/.,]|năm|nam)?\s*{_Y}$"),  # tháng 3/2022, T3/2022
    re.compile(rf"^\d{{1,2}}\s*[-/.]\s*{_M}\s*[-/.]\s*{_Y}$"),           # 15/03/2022
    re.compile(rf"^{_Y}\s*[-/.]\s*{_M}\s*[-/.]\s*\d{{1,2}}$"),           # 2022-03-15
]
# "Mar 2022", "Mar, 2022", "Oct/2020", "Oct-2020", "Sept. 2021", có ngày: "August 1, 2009", "1st August 2009"
_DAY = r"(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?"
_EN_MONTH_RE = re.compile(rf"^(?:{_DAY}\s*[\s/-]\s*)?(?P<mon>[a-z]{{3,9}})\.?\s*[,/-]?\s*(?:{_DAY}(?:\s*,\s*|\s+))?" + _Y + "$")
_YEAR_ONLY_RE = re.compile("^" + _Y + "$")


def is_present(s: str | None) -> bool:
    """'hiện tại', 'present'... -> True (việc đang làm)."""
    return bool(s) and normalize(s).strip(" .") in _PRESENT


def parse_ym(s: str | int | None, *, role: str = "start") -> str | None:
    """Đưa ngày tháng nhiều kiểu viết về dạng "YYYY-MM". Không đọc được -> None (nơi gọi gắn cờ `date_unparsed`).

    Đọc được: "2022-03", "03/2022", "tháng 3/2022", "T3/2022", "Thg 3 2022", "15/03/2022", "Mar 2022", "Oct/2020",
    "August 1, 2009", "2022".
    Chỉ có năm: ngày bắt đầu -> tháng 01, ngày kết thúc -> tháng 12.
    "hiện tại" / "present" trả None; dùng `is_present` để nhận biết.
    """
    if s is None:
        return None
    if isinstance(s, int):
        s = str(s)
    t = normalize(s).strip(" .,")
    if not t:
        return None
    for pat in _YM_PATTERNS:
        m = pat.match(t)
        if m:
            return f"{int(m.group('y')):04d}-{int(m.group('m')):02d}"
    m = _EN_MONTH_RE.match(t)
    if m:
        mon = _MONTHS_EN.get(m.group("mon")[:4]) or _MONTHS_EN.get(m.group("mon")[:3])
        if mon:
            return f"{int(m.group('y')):04d}-{mon:02d}"
    m = _YEAR_ONLY_RE.match(t)
    if m:
        return f"{int(m.group('y')):04d}-{'01' if role == 'start' else '12'}"
    return None


def is_year_only(s: str | int | None) -> bool:
    return s is not None and bool(_YEAR_ONLY_RE.match(normalize(str(s)).strip(" .,")))
