"""Đọc học vấn (bậc học, trường, GPA, chứng chỉ) và ngoại ngữ từ CV và JD.

Dùng chung cho cả CV và JD để hai phía được đọc CÙNG một cách:

- Trường học: bảng `schools.yaml` (mã trường + nhóm, vd `hust` thuộc nhóm `bach_khoa`). Văn bản -> tập thẻ (mã
  trường và nhóm của nó). JD ghi "Bách khoa" -> {bach_khoa}; CV ghi "ĐH Bách khoa Hà Nội" -> {hust, bach_khoa} -> khớp.
  JD ghi tên một TRƯỜNG cụ thể thì chỉ trường đó đạt (phía JD không mở rộng sang nhóm). Dòng yêu cầu JD chỉ được đọc
  tên trường khi có từ gợi ý ("ưu tiên", "tốt nghiệp", "trường"...).
- GPA: quy về khoảng [0, 1] = GPA thang 4 chia 4. Thang 10 (và 100) đổi sang thang 4 theo mốc xếp loại của quy chế
  đào tạo (Trung bình 5,0 = 2,0 · Khá 7,0 = 2,5 · Giỏi 8,0 = 3,2 · Xuất sắc 9,0 = 3,6), không chia tỉ lệ thẳng.
  Không ghi thang thì đoán: <= 4 là thang 4, <= 10 là thang 10, <= 100 là thang 100. Chỉ ghi xếp loại ("loại Khá",
  "Very good") -> lấy mức thấp nhất của loại đó trên thang 4, ghi `scale = 0` (hiển thị lại bằng tên loại).
- Ngoại ngữ: điểm từng kỳ thi (TOEIC, IELTS, TOEFL, JLPT...) quy về MỘT thang chung theo khung CEFR (A1 = 1 ... C2 = 6),
  nội suy giữa các mốc trong `language_tests.yaml`. Nhờ vậy JD cần "TOEIC 550" (B1 = 3,0) thì CV có "IELTS 6.0" (~4,3)
  vẫn đạt. JD cho chọn giữa NHIỀU ngôn ngữ ("TOEIC 600 hoặc tiếng Nhật N3") -> các yêu cầu cùng nhóm `alt`, đạt một
  trong số đó là đủ.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from cvmatch.shared.text_tools.normalize import nfc, normalize, strip_diacritics

# Cấp CEFR viết tắt: "b2", "c 1"... -> (chữ, số)
_CEFR_RE = re.compile(r"(?<![a-z0-9])([abc])\s?([12])(?![a-z0-9])")
_CEFR_BASE = {"a": 1, "b": 3, "c": 5}     # A1 = 1, A2 = 2, B1 = 3, B2 = 4, C1 = 5, C2 = 6
_NUM_RE = r"(\d+(?:[.,]\d+)?)"
# Bậc học -> mẫu nhận diện (trên văn bản đã bỏ dấu)
_DEGREES = {
    "phd": r"tien si|ph\.?d\.?|doctorate|doctor(?: of\b|$)",
    "master": r"thac si|master(?:['’]s)?|mba|m\.\s?(?:sc|eng)|msc|meng",
    "bachelor": r"dai hoc|cu nhan|bachelor(?:['’]s)?|(?:bang|tot nghiep) ky su|^ky su$|"
                r"b\.\s?(?:sc|eng|e|s|a|tech)|bsc|beng|btech",
    "college": r"cao dang|associate(?:['’]s)? degree|^associate$|college",
}
IT_MAJOR = re.compile(r"\b(?:cntt|it|cong nghe thong tin|khoa hoc may tinh|k[yĩi] thuat phan mem|"
                      r"information technology|computer science|software engineering)\b")
_BUSINESS_MAJOR = re.compile(r"\b(?:business administration|quan tri kinh doanh)\b")
CERT_WORD = r"chung chi|certifications?|certificates?"
# Từ thừa ở đầu / cuối tên chứng chỉ
_CERT_PREFIX = re.compile(rf"^(?:(?:uu tien|co|hold|have|must|valid|current|an?|the|{CERT_WORD})\s+)+")
_CERT_SUFFIX = re.compile(rf"(?:\s+(?:{CERT_WORD}|accepted|required|preferred))+$")
# Tên viết tắt -> tên đầy đủ
_CERT_ALIAS = {"aws saa": "aws solutions architect associate", "aws certified solutions architect associate":
               "aws solutions architect associate"}


def degree_level(text: str | None) -> str | None:
    """Bậc học ghi trong văn bản: "Cử nhân CNTT" -> "bachelor"; không thấy -> None."""
    folded = strip_diacritics(normalize(text)).rstrip(".")
    folded = re.sub(r"\bm\.b\.a\b", "mba", folded)
    return next((level for level, pattern in _DEGREES.items() if re.search(rf"\b(?:{pattern})\b", folded)), None)


def lowest_degree_level(text: str | None) -> str | None:
    """Bậc THẤP NHẤT trong văn bản, dùng cho yêu cầu JD: "Đại học/cao đẳng" -> "college" (cao đẳng là đủ).

    "college" tiếng Anh đứng cạnh một bậc khác chỉ là "trường" ("Bachelor's degree from a college") -> bỏ qua.
    """
    folded = strip_diacritics(normalize(text)).rstrip(".")
    found = [level for level, pattern in _DEGREES.items() if re.search(rf"\b(?:{pattern})\b", folded)]
    if len(found) > 1 and found[-1] == "college" and not re.search(r"\b(?:cao dang|associate)\b", folded):
        found.pop()
    return found[-1] if found else None


# Bậc học suy từ TÊN TRƯỜNG khi CV không ghi bậc ("Information Technology — PTIT"): tên mọi trường đại học / học viện
# đều có một trong các từ này, nên không cần danh sách trường.
_UNIVERSITY = re.compile(r"\b(?:dai hoc|truong dh|hoc vien|university|universite|institute|polytechnic university|"
                         r"academy)\b|^dh\b")
# "polytechnic" đứng một mình không đủ kết luận: "Ho Chi Minh City Polytechnic" là Đại học Bách khoa; chỉ FPT
# Polytechnic là tên một trường cao đẳng
_COLLEGE = re.compile(r"\b(?:cao dang|college|fpt polytechnic)\b")


def school_level(school: str | None) -> str | None:
    """Bậc học suy từ tên trường: đại học / học viện -> bachelor; cao đẳng -> college; không rõ -> None."""
    if not school or not str(school).strip():
        return None
    folded = strip_diacritics(normalize(str(school)))
    if _UNIVERSITY.search(folded):
        return "bachelor"
    return "college" if _COLLEGE.search(folded) else None


def certificate_name(text: str) -> str:
    """Tên chứng chỉ gọn để so: bỏ dấu, bỏ từ thừa ("chứng chỉ", "ưu tiên", "required"), đổi tên viết tắt.

    certificate_name("Ưu tiên chứng chỉ AWS SAA") -> "aws solutions architect associate"
    """
    name = strip_diacritics(normalize(text)).strip(" .,:;-")
    name = " ".join(re.sub(r"[:;,‐‑–—-]", " ", name).split())
    name = _CERT_SUFFIX.sub("", _CERT_PREFIX.sub("", name))
    return _CERT_ALIAS.get(name, name)


def education_major_group(major: str, lookup) -> str | None:
    """Nhóm ngành: "it" (CNTT), "related", "other" hoặc None nếu không rõ."""
    folded = strip_diacritics(normalize(major))
    if IT_MAJOR.search(folded):
        return "it"
    return lookup.major_group_of(major) or ("other" if _BUSINESS_MAJOR.search(folded) else None)


def fold(s: str | None) -> str:
    """Dạng gọn để so khớp: chữ thường, bỏ dấu, mọi ký tự không phải chữ / số thành một khoảng trắng.

    Có thêm khoảng trắng ở hai đầu để tìm " từ " là khớp trọn từ: fold("ĐH Bách khoa!") -> " dh bach khoa ".
    """
    if not s:
        return ""
    text = re.sub(r"[^a-z0-9.,+]+", " ", strip_diacritics(nfc(str(s)).lower()))
    text = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", text)      # giữ dấu thập phân "6.5", bỏ dấu câu
    return " " + re.sub(r"\s+", " ", text).strip() + " "


def _num(text: str) -> float:
    """ "6,5" hoặc "6.5" -> 6.5"""
    return float(text.replace(",", "."))


# --------------------------------------------------------------------------- trường học


@dataclass(frozen=True)
class _Alias:
    folded: str            # tên đã fold (có khoảng trắng hai đầu để khớp trọn từ)
    tag: str               # mã trường hoặc mã nhóm
    is_school: bool


@dataclass
class SchoolCatalog:
    names: dict[str, str]                    # mã trường / nhóm -> tên hiển thị
    groups_of: dict[str, list[str]]          # mã trường -> các nhóm của nó
    aliases: list[_Alias]                    # tên trường trước tên nhóm, tên dài trước tên ngắn

    @classmethod
    def from_file(cls, path: str | Path) -> "SchoolCatalog":
        with Path(path).open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        names: dict[str, str] = {}
        groups_of: dict[str, list[str]] = {}
        aliases: list[_Alias] = []
        for group_id, group in (data.get("groups") or {}).items():
            names[group_id] = group["name"]
            aliases += [_Alias(fold(a), group_id, False) for a in group.get("aliases") or []]
        for school_id, school in (data.get("schools") or {}).items():
            names[school_id] = school["name"]
            groups_of[school_id] = list(school.get("groups") or [])
            for group_id in groups_of[school_id]:
                if group_id not in names:
                    raise ValueError(f"{path}: trường {school_id} thuộc nhóm {group_id} chưa khai báo")
            aliases += [_Alias(fold(a), school_id, True) for a in [school["name"], *(school.get("aliases") or [])]]
        aliases.sort(key=lambda a: (not a.is_school, -len(a.folded)))
        return cls(names, groups_of, aliases)

    def tags(self, text: str | None, expand_groups: bool = True) -> list[str]:
        """Văn bản -> thẻ trường (mã trường + nhóm của nó; chỉ có nhóm khi văn bản không nói rõ trường nào).

        `expand_groups=False` (phía JD): không thêm nhóm của trường. JD "ưu tiên Bách khoa Hà Nội" chỉ là `hust`, CV
        Bách khoa TP.HCM không đạt. Phía CV giữ mặc định để JD ghi tên nhóm ("Bách khoa") vẫn khớp.

        Tên trường được xét trước: "Đại học Bách khoa Hà Nội" -> `hust` (+ `bach_khoa`); tên nhóm "đại học bách khoa"
        nằm chồng lên đoạn đã khớp nên bị bỏ qua.
        """
        folded = fold(text)
        if not folded.strip():
            return []
        taken: list[tuple[int, int]] = []        # các đoạn đã khớp (đầu, cuối)
        tags: list[str] = []
        for alias in self.aliases:
            search_from = 0
            while (start := folded.find(alias.folded, search_from)) >= 0:
                end = start + len(alias.folded)
                search_from = start + 1
                # chồng lên đoạn đã khớp (không tính khoảng trắng ở hai đầu) -> bỏ
                if any(start < taken_end and taken_start < end - 1 for taken_start, taken_end in taken):
                    continue
                taken.append((start + 1, end - 1))
                for tag in [alias.tag, *(self.groups_of.get(alias.tag, []) if expand_groups else [])]:
                    if tag not in tags:
                        tags.append(tag)
        return tags

    def name(self, tag: str) -> str:
        return self.names.get(tag, tag)


_SCHOOL_CTX_RE = re.compile(r" (?:uu tien|tot nghiep|sinh vien|cuu sinh vien|truong|dai hoc|dh|hoc vien|hv|"
                            r"university|graduated?|alumni|bang cap) ")


def school_context(text: str | None) -> bool:
    """Dòng yêu cầu JD có nói về trường học không ("Kinh nghiệm lĩnh vực bưu chính viễn thông" -> không)."""
    return bool(_SCHOOL_CTX_RE.search(fold(text)))


# --------------------------------------------------------------------------- GPA


_GPA_WORD_RE = re.compile(r"\b(?:gpa|cpa|diem trung binh(?: tich luy)?|diem tb|dtb)\b")


# Thang 10 -> thang 4 theo mốc xếp loại của quy chế đào tạo đại học; giữa hai mốc thì nội suy.
# Vd 7,5/10 nằm giữa (7,0 -> 2,5) và (8,0 -> 3,2) -> 2,85/4.
_TEN_TO_FOUR = ((0.0, 0.0), (5.0, 2.0), (7.0, 2.5), (8.0, 3.2), (9.0, 3.6), (10.0, 4.0))
_FOUR_TO_TEN = tuple((y, x) for x, y in _TEN_TO_FOUR)
# Xếp loại -> mức thấp nhất trên thang 4.
_GRADES = {"xuat sac": 3.6, "excellent": 3.6, "gioi": 3.2, "very good": 3.2, "kha": 2.5, "good": 2.5,
           "trung binh kha": 2.25, "fairly good": 2.25, "average good": 2.25, "trung binh": 2.0, "average": 2.0}
_GRADE_NAMES = ((3.6, "Xuất sắc"), (3.2, "Giỏi"), (2.5, "Khá"), (2.25, "Trung bình khá"), (2.0, "Trung bình"))
_GRADE_RE = re.compile(rf"(?<![a-z])({'|'.join(sorted(_GRADES, key=len, reverse=True))})(?![a-z])")
# Câu văn tự do: chỉ đọc xếp loại có từ dẫn ("loại Khá", "bằng Giỏi"), để không nhầm "tiếng Anh khá".
_GRADE_CTX_RE = re.compile(r"(?<![a-z])(?:xep loai|loai|bang|hang)\s*:?\s*(xuat sac|trung binh kha|trung binh|gioi|kha)"
                           r"(?![a-z])")


def _interp(points, x: float) -> float:
    """Nội suy tuyến tính: tìm đoạn [x0, x1] chứa x trong bảng mốc, lấy giá trị nằm giữa y0 và y1 theo tỉ lệ."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1] if x > points[-1][0] else points[0][1]


def _to_frac(value: float, scale: float) -> float:
    """GPA trên thang `scale` -> khoảng [0, 1]."""
    if scale == 10.0:
        return _interp(_TEN_TO_FOUR, value) / 4.0
    if scale == 100.0:
        return _interp(_TEN_TO_FOUR, value / 10.0) / 4.0
    return value / scale


def _from_frac(frac: float, scale: float) -> float:
    """Ngược lại với `_to_frac`."""
    if scale == 10.0:
        return _interp(_FOUR_TO_TEN, frac * 4.0)
    if scale == 100.0:
        return _interp(_FOUR_TO_TEN, frac * 4.0) * 10.0
    return frac * scale


def _grade(match: re.Match | None) -> tuple[float, float] | None:
    return (round(_GRADES[match.group(1)] / 4.0, 4), 0.0) if match else None


def gpa_from_text(text: str | None) -> tuple[float, float] | None:
    """Câu văn tự do (mô tả học vấn CV, dòng yêu cầu JD): 'Tốt nghiệp loại Giỏi' -> (0.8, 0)."""
    return _grade(_GRADE_CTX_RE.search(strip_diacritics(nfc(text or "").lower())))


def parse_gpa(value) -> tuple[float, float] | None:
    """Đọc GPA -> (giá trị trong [0, 1], thang). Không đọc được -> None.

    '3.2/4' -> (0.8, 4); '8,5' -> (0.85, 10); 3.6 -> (0.9, 4); 'Giỏi' -> (0.8, 0).
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number, scale = float(value), None
    else:
        match = re.search(rf"{_NUM_RE}\s*(?:/|tren|trên|out of)\s*{_NUM_RE}", str(value), re.I)   # "3.2/4"
        if match:
            number, scale = _num(match.group(1)), _num(match.group(2))
        else:
            match = re.search(_NUM_RE, str(value))
            if not match:      # không có số -> thử đọc xếp loại
                return _grade(_GRADE_RE.search(strip_diacritics(nfc(str(value)).lower())))
            number, scale = _num(match.group(1)), None
    if scale is None:          # không ghi thang -> đoán theo độ lớn
        scale = 4.0 if number <= 4.0 else 10.0 if number <= 10.0 else 100.0 if number <= 100.0 else None
    if not scale or scale <= 0 or not 0 <= number <= scale:
        return None
    return round(_to_frac(number, scale), 4), scale


def gpa_requirement(text: str) -> tuple[float, float] | None:
    """Dòng yêu cầu JD: 'GPA từ 3.0/4 trở lên' -> (0.75, 4); 'Tốt nghiệp loại Khá trở lên' -> (0.625, 0).

    Dòng không nhắc GPA / xếp loại -> None.
    """
    folded = strip_diacritics(nfc(text).lower())
    match = _GPA_WORD_RE.search(folded)
    if match and (gpa := parse_gpa(folded[match.end(): match.end() + 40])):   # đọc 40 ký tự sau chữ "GPA"
        return gpa
    return gpa_from_text(text)


def format_gpa(frac: float | None, scale: float | None) -> str | None:
    """(0.8, 4) -> '3,2/4'; (0.85, 10) -> '8,5/10'; (0.625, 0) -> 'loại Khá'."""
    if frac is None or scale is None:
        return None
    if scale == 0:
        four_scale = frac * 4.0 + 1e-6      # + 1e-6 để 3.2 không bị làm tròn thành 3.1999 rồi rơi xuống loại dưới
        return "loại " + next((name for minimum, name in _GRADE_NAMES if four_scale >= minimum), _GRADE_NAMES[-1][1])
    value = _from_frac(frac, scale)
    text = (f"{value:.2f}".rstrip("0").rstrip(".") if scale <= 10 else f"{value:.0f}").replace(".", ",")
    return f"{text}/{scale:g}"


# --------------------------------------------------------------------------- ngoại ngữ


@dataclass(frozen=True)
class LangScore:
    lang: str           # en | ja | ko | zh | fr | de
    test: str           # toeic | ielts | ... | cefr
    score: float
    cefr: float         # thang chung A1 = 1 ... C2 = 6
    text: str           # cách ghi để hiển thị, vd "TOEIC 550"


@dataclass(frozen=True)
class _Test:
    key: str
    label: str
    lang: str
    pattern: re.Pattern
    lo: float                          # điểm thấp nhất có thể của kỳ thi
    hi: float                          # điểm cao nhất có thể
    anchors: tuple[tuple[float, float], ...]   # các mốc (điểm kỳ thi, mức CEFR)
    bare: re.Pattern | None = None     # cách ghi không tên kỳ thi ("N2", "bậc 4"): chỉ đọc khi dòng nói rõ ngôn ngữ
    alias: re.Pattern | None = None    # tên kỳ thi, để tìm vị trí nhắc tới ngôn ngữ (cho lựa chọn "hoặc")


@dataclass
class LanguageTests:
    tests: list[_Test]
    lang_words: dict[str, list[str]]          # mã ngôn ngữ -> từ chỉ ngôn ngữ đã fold ("tieng anh", "english")
    lang_names: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: str | Path) -> "LanguageTests":
        with Path(path).open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        tests = []
        for key, test in (data.get("tests") or {}).items():
            alias = "|".join(re.escape(fold(a).strip()) for a in test["aliases"])
            number = test.get("number", r"\d+(?:[.,]\d+)?")
            # Đọc được: "toeic 550", "toeic từ 550 trở lên", "ielts >= 6.0", "jlpt n2", "550 toeic",
            # "toeic 2023: 750" (bỏ qua số năm thi)
            pattern = re.compile(rf"(?<![a-z0-9])(?:{alias})(?:\s+(?:[a-z]+\s+){{0,3}}?)?\s*"
                                 rf"(?:(?:19|20)\d\d\s+(?:[a-z]+\s+){{0,2}})?({number})(?![0-9])"
                                 rf"|(?<![0-9.,])({number})\s+(?:diem\s+)?(?:{alias})(?![a-z0-9])")
            anchors = tuple(sorted((float(x), float(y)) for x, y in test["anchors"]))
            lo, hi = (float(x) for x in test["range"])
            bare = re.compile(rf"(?<![a-z0-9]){test['bare']}(?![a-z0-9])") if test.get("bare") else None
            tests.append(_Test(key, test.get("label", key.upper()), test["language"], pattern, lo, hi, anchors, bare,
                               re.compile(rf"(?<![a-z0-9])(?:{alias})(?![a-z])")))
        languages = data.get("languages") or {}
        words = {lang: [fold(w).strip() for w in info["words"]] for lang, info in languages.items()}
        names = {lang: info.get("name", lang) for lang, info in languages.items()}
        return cls(tests, words, names)

    @staticmethod
    def _to_cefr(test: _Test, value: float) -> float:
        """Điểm kỳ thi -> thang CEFR bằng nội suy giữa các mốc.

        Kỳ thi có điểm càng thấp càng giỏi (vd JLPT: N1 giỏi hơn N5) có mốc giảm dần -> đặt hai đầu ngược lại.
        """
        points = ((test.lo, 0.0), *test.anchors, (test.hi, 6.0)) if test.anchors[0][1] < test.anchors[-1][1] else \
            ((test.lo, 6.0), *test.anchors, (test.hi, 0.0))
        points = tuple(sorted(set(points)))
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            if x0 <= value <= x1:
                return round(y0 + (y1 - y0) * (value - x0) / (x1 - x0), 4) if x1 > x0 else y1
        return points[-1][1] if value > points[-1][0] else points[0][1]

    def langs_in(self, text_folded: str) -> list[str]:
        """Các ngôn ngữ được nhắc tên trong văn bản."""
        return [lang for lang, words in self.lang_words.items() if any(f" {w} " in text_folded for w in words)]

    def mentions(self, text_folded: str) -> list[tuple[int, str]]:
        """Các vị trí nhắc tới ngôn ngữ (từ chỉ ngôn ngữ hoặc tên kỳ thi), theo thứ tự trong văn bản."""
        positions = [(m.start(), lang) for lang, words in self.lang_words.items() for w in words
                     for m in re.finditer(re.escape(f" {w} "), text_folded)]
        positions += [(m.start(), test.lang) for test in self.tests if test.alias
                      for m in test.alias.finditer(text_folded)]
        return sorted(positions)

    def scores(self, text: str | None, lang_hint: str | None = None) -> list[LangScore]:
        """Mọi điểm ngoại ngữ đọc được trong văn bản.

        `lang_hint`: ngôn ngữ của dòng (vd trường `language` của CV), cần cho cách ghi CEFR trơn ("B2"); không có thì
        lấy từ chỉ ngôn ngữ trong chính văn bản.
        """
        folded = fold(text)
        if not folded.strip():
            return []
        results: list[LangScore] = []
        langs = [lang_hint] if lang_hint else self.langs_in(folded)
        for test in self.tests:
            hits = [m.group(1) or m.group(2) for m in test.pattern.finditer(folded)]
            if not hits and test.bare is not None and test.lang in langs:
                hits = [m.group(1) for m in test.bare.finditer(folded)]
            for raw in hits:
                value = _num(raw)
                if not test.lo <= value <= test.hi:       # điểm ngoài thang của kỳ thi -> đọc nhầm, bỏ
                    continue
                label = test.label.format(raw) if "{}" in test.label else f"{test.label} {raw}"
                results.append(LangScore(test.lang, test.key, value, self._to_cefr(test, value), label))
        if len(langs) == 1:   # "B2" chỉ có nghĩa khi biết là ngôn ngữ nào
            for match in _CEFR_RE.finditer(folded):
                level = _CEFR_BASE[match.group(1)] + int(match.group(2)) - 1
                results.append(LangScore(langs[0], "cefr", float(level), float(level),
                                         (match.group(1) + match.group(2)).upper()))
        return results

    def lang_of(self, text: str | None) -> str | None:
        """Ngôn ngữ duy nhất được nhắc tên trong văn bản; không có hoặc nhiều hơn một -> None."""
        langs = self.langs_in(fold(text))
        return langs[0] if len(langs) == 1 else None

    def name(self, lang: str) -> str:
        return self.lang_names.get(lang, lang)


_OR_RE = re.compile(r" (?:hoac|or|hay) ")


def _alt_links(line: str, tests: LanguageTests) -> list[tuple[str, str]]:
    """Các cặp ngôn ngữ thay thế nhau trên một dòng: ngôn ngữ nhắc CUỐI trước "hoặc" khác ngôn ngữ nhắc ĐẦU sau nó.

    "TOEIC 600 hoặc tiếng Nhật N3" -> [(en, ja)]; "TOEIC 550 hoặc IELTS 5.0, tiếng Nhật N3 là lợi thế" -> [] (cùng en).
    """
    folded = fold(line)
    mentions = tests.mentions(folded)
    pairs = []
    for match in _OR_RE.finditer(folded):
        left = [lang for position, lang in mentions if position <= match.start()]
        right = [lang for position, lang in mentions if position >= match.end() - 1]
        if left and right and left[-1] != right[0]:
            pairs.append((left[-1], right[0]))
    return pairs


def language_requirements(lines: list[str], tests: LanguageTests) -> list[dict]:
    """Các dòng yêu cầu JD -> [{lang, cefr, text[, alt]}], mỗi ngôn ngữ một mục.

    Nhiều cách đạt cùng ngôn ngữ ("TOEIC 550 hoặc IELTS 5.0") -> lấy mức THẤP nhất trong các lựa chọn.
    Chỉ nêu năng lực mà không có điểm ở dòng nào -> giữ nguyên dòng, cefr = None.
    Chọn giữa các ngôn ngữ ("TOEIC 600 hoặc tiếng Nhật N3") -> các mục mang cùng số nhóm `alt`; đạt một là đủ.
    """
    def unscored(line: str) -> list[str]:
        """Bỏ tên ngôn ngữ, phần còn lại chỉ được mô tả năng lực sử dụng."""
        text = fold(line).replace(" ngoai ngu ", " ")
        langs = tests.langs_in(text)
        if not langs:
            return []
        for lang in langs:
            for word in tests.lang_words[lang]:
                text = text.replace(f" {word} ", " ")
        text = re.sub(r"^(?:uu tien|yeu cau|bat buoc|preferred|nice to have)\b *", "", text.strip())
        text = re.sub(r"\b(?:la (?:mot )?loi the|(?:is )?(?:preferred|required|a plus))$", "", text)
        text = re.sub(r"^(?:co )?(?:kha nang|ky nang|trinh do|ability to)\b", "", text)
        # Chỉ nhận đối tượng là tài liệu khi nói về đọc hiểu.
        reading = r"doc(?: hieu)?(?: duoc)?(?: tai lieu(?: ky thuat| chuyen nganh)?)?"
        usage = rf"{reading}|giao tiep|su dung|nghe|noi|viet|communicat(?:e|ion)|written|spoken|verbal"
        level = (r"thanh thao|luu loat|tot|kha|co ban|(?:professional )?(?:working )?proficien(?:t|cy)|"
                 r"fluen(?:t|cy)|good|strong|excellent")
        rest = re.sub(rf"\b(?:{usage}|{level}|skills?)\b", "", text)
        return langs if not re.sub(r"\b(?:va|hoac|bang|and|or|in)\b", "", rest).strip() else []

    lowest_by_lang: dict[str, LangScore] = {}
    without_score: dict[str, str] = {}
    groups: list[set[str]] = []        # các nhóm ngôn ngữ thay thế nhau
    for line in lines:
        scores = tests.scores(line)
        if not scores:
            for lang in unscored(line):
                without_score.setdefault(lang, line)
        for score in scores:
            if score.lang not in lowest_by_lang or score.cefr < lowest_by_lang[score.lang].cefr:
                lowest_by_lang[score.lang] = score
        for lang_a, lang_b in _alt_links(line, tests):
            # gộp nhóm: cặp mới dính tới nhóm cũ thì nhập chung
            merged, others = {lang_a, lang_b}, []
            for group in groups:
                if group & merged:
                    merged |= group
                else:
                    others.append(group)
            groups = [*others, merged]
    langs = lowest_by_lang.keys() | without_score.keys()
    groups = [group for group in (g & langs for g in groups) if len(group) > 1]
    requirements = [{"lang": s.lang, "cefr": s.cefr, "text": s.text} for s in lowest_by_lang.values()]
    requirements.extend({"lang": lang, "cefr": None, "text": line}
                        for lang, line in without_score.items() if lang not in lowest_by_lang)
    for item in requirements:
        group_number = next((i for i, group in enumerate(groups) if item["lang"] in group), None)
        if group_number is not None:
            item["alt"] = group_number
    return requirements


def cv_language_scores(cv: dict, tests: LanguageTests) -> list[LangScore]:
    """Điểm ngoại ngữ của CV, đọc từ `languages` ({language, note} hoặc chuỗi) và `certificates`.

    Bỏ bản trùng (cùng ngôn ngữ, cùng kỳ thi, cùng điểm).
    """
    found: list[LangScore] = []
    for item in cv.get("languages") or []:
        if isinstance(item, dict):
            lang_text = item.get("language") or item.get("name") or ""
            rest = " ".join(str(v) for k, v in item.items() if k not in ("language", "name") and v)
            found += tests.scores(f"{lang_text} {rest}", tests.lang_of(lang_text))
        elif isinstance(item, str):
            found += tests.scores(item)
    for certificate in cv.get("certificates") or []:
        if isinstance(certificate, dict):
            text = " ".join(str(v) for v in certificate.values() if v)
        else:
            text = str(certificate)
        found += [score for score in tests.scores(text) if score.test != "cefr" or tests.lang_of(text)]
    seen, unique = set(), []
    for score in found:
        if (score.lang, score.test, score.score) not in seen:
            seen.add((score.lang, score.test, score.score))
            unique.append(score)
    return unique
