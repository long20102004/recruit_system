"""Hoc van (truong, GPA) va ngoai ngu - doc tu CV va JD (S09, feature C2, C3, C4).

Dung chung cho Luong A (CV) va Luong B (JD) de hai phia CUNG cach doc:

- Truong hoc: `schools.yaml` (ma truong + nhom, vd `hust` thuoc nhom `bach_khoa`). Van ban -> tap the (ma truong va
  nhom cua no). JD ghi "Bách khoa" -> {bach_khoa}; CV ghi "ĐH Bách khoa Hà Nội" -> {hust, bach_khoa} -> khop.
  JD ghi ten TRUONG thi chi truong do dat (phia JD khong mo rong sang nhom); dong yeu cau JD chi duoc doc truong khi
  co tu ngu canh ("ưu tiên", "tốt nghiệp", "trường", ...).
- GPA: quy ve [0, 1] = GPA thang 4 / 4. Thang 10 (va 100) doi sang thang 4 theo moc xep loai cua quy che dao tao
  (TB 5,0 = 2,0 · Kha 7,0 = 2,5 · Gioi 8,0 = 3,2 · Xuat sac 9,0 = 3,6), khong chia tuyen tinh. Khong ghi thang ->
  doan: <= 4 la thang 4, <= 10 la thang 10, <= 100 la thang 100. Xep loai ("loại Khá", "Giỏi", "Very good") -> can
  duoi cua loai do tren thang 4, `scale = 0` (hien thi lai bang ten loai).
- Ngoai ngu: diem tung ky thi (TOEIC, IELTS, TOEFL, JLPT, ...) quy ve MOT thang chung theo khung CEFR
  (A1 = 1 ... C2 = 6), noi suy tuyen tinh giua cac moc trong `language_tests.yaml`. Nho vay JD can "TOEIC 550"
  (B1 = 3,0) thi CV co "IELTS 6.0" (~4,3) van dat. JD ghi lua chon giua NHIEU ngon ngu ("TOEIC 600 hoặc tiếng Nhật
  N3") -> cac yeu cau cung nhom `alt`, dat mot trong so do la du.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from cvmatch.shared.text_tools.normalize import nfc, normalize, strip_diacritics

_CEFR_RE = re.compile(r"(?<![a-z0-9])([abc])\s?([12])(?![a-z0-9])")
_CEFR_BASE = {"a": 1, "b": 3, "c": 5}
_NUM_RE = r"(\d+(?:[.,]\d+)?)"
_DEGREES = {
    "phd": r"tien si|ph\.?d\.?|doctorate|doctor(?: of\b|$)",
    "master": r"thac si|master(?:['’]s)?",
    "bachelor": r"dai hoc|cu nhan|bachelor(?:['’]s)?|(?:bang|tot nghiep) ky su|^ky su$",
    "college": r"cao dang|associate(?:['’]s)? degree|^associate$|college",
}
IT_MAJOR = re.compile(r"\b(?:cntt|it|cong nghe thong tin|khoa hoc may tinh|k[yĩi] thuat phan mem|"
                      r"information technology|computer science|software engineering)\b")
_BUSINESS_MAJOR = re.compile(r"\b(?:business administration|quan tri kinh doanh)\b")
CERT_WORD = r"chung chi|certifications?|certificates?"
_CERT_PREFIX = re.compile(rf"^(?:(?:uu tien|co|hold|have|must|valid|current|an?|the|{CERT_WORD})\s+)+")
_CERT_SUFFIX = re.compile(rf"(?:\s+(?:{CERT_WORD}|accepted|required|preferred))+$")
_CERT_ALIAS = {"aws saa": "aws solutions architect associate", "aws certified solutions architect associate":
               "aws solutions architect associate"}


def degree_level(text: str | None) -> str | None:
    folded = strip_diacritics(normalize(text)).rstrip(".")
    return next((level for level, pat in _DEGREES.items() if re.search(rf"\b(?:{pat})\b", folded)), None)


# Loai co so dao tao doc tu TEN TRUONG khi CV khong ghi bac hoc ("Information Technology — PTIT"): moi truong dai hoc /
# hoc vien deu co mot trong cac tu nay trong ten, khong can danh sach truong.
_UNIVERSITY = re.compile(r"\b(?:dai hoc|truong dh|hoc vien|university|universite|institute|polytechnic university|"
                         r"academy)\b|^dh\b")
_COLLEGE = re.compile(r"\b(?:cao dang|college|polytechnic)\b")


def school_level(school: str | None) -> str | None:
    """Bac hoc suy tu ten truong: dai hoc / hoc vien -> bachelor; cao dang -> college; khong ro -> None."""
    if not school or not str(school).strip():
        return None
    folded = strip_diacritics(normalize(str(school)))
    if _UNIVERSITY.search(folded):
        return "bachelor"
    return "college" if _COLLEGE.search(folded) else None


def certificate_name(text: str) -> str:
    name = strip_diacritics(normalize(text)).strip(" .,:;-")
    name = " ".join(re.sub(r"[:;,‐‑–—-]", " ", name).split())
    name = _CERT_SUFFIX.sub("", _CERT_PREFIX.sub("", name))
    return _CERT_ALIAS.get(name, name)


def education_major_group(major: str, lookup) -> str | None:
    folded = strip_diacritics(normalize(major))
    if IT_MAJOR.search(folded):
        return "it"
    return lookup.major_group_of(major) or ("other" if _BUSINESS_MAJOR.search(folded) else None)


def fold(s: str | None) -> str:
    """So khop alias: NFC, chu thuong, bo dau, moi ky tu khong phai chu / so -> mot khoang trang."""
    if not s:
        return ""
    t = re.sub(r"[^a-z0-9.,+]+", " ", strip_diacritics(nfc(str(s)).lower()))
    t = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", t)          # giu dau thap phan "6.5", bo dau cau
    return " " + re.sub(r"\s+", " ", t).strip() + " "


def _num(s: str) -> float:
    return float(s.replace(",", "."))


# --------------------------------------------------------------------------- truong hoc


@dataclass(frozen=True)
class _Alias:
    folded: str            # da fold, co khoang trang hai dau de so khop ca tu
    tag: str               # ma truong hoac ma nhom
    is_school: bool


@dataclass
class SchoolCatalog:
    names: dict[str, str]                    # ma truong / nhom -> ten hien thi
    groups_of: dict[str, list[str]]          # ma truong -> cac nhom
    aliases: list[_Alias]                    # truong truoc nhom, dai truoc ngan

    @classmethod
    def from_file(cls, path: str | Path) -> "SchoolCatalog":
        with Path(path).open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        names: dict[str, str] = {}
        groups_of: dict[str, list[str]] = {}
        aliases: list[_Alias] = []
        for gid, g in (data.get("groups") or {}).items():
            names[gid] = g["name"]
            aliases += [_Alias(fold(a), gid, False) for a in g.get("aliases") or []]
        for sid, s in (data.get("schools") or {}).items():
            names[sid] = s["name"]
            groups_of[sid] = list(s.get("groups") or [])
            for g in groups_of[sid]:
                if g not in names:
                    raise ValueError(f"{path}: truong {sid} thuoc nhom {g} chua khai bao")
            aliases += [_Alias(fold(a), sid, True) for a in [s["name"], *(s.get("aliases") or [])]]
        aliases.sort(key=lambda a: (not a.is_school, -len(a.folded)))
        return cls(names, groups_of, aliases)

    def tags(self, text: str | None, expand_groups: bool = True) -> list[str]:
        """Van ban -> the truong (ma truong + nhom cua no; chi nhom khi van ban khong noi ro truong nao).

        `expand_groups=False` (phia JD): khong them nhom cua truong - JD "ưu tiên Bách khoa Hà Nội" chi la `hust`,
        CV Bach khoa TP.HCM khong dat. Phia CV giu mac dinh de JD ghi ten nhom van khop.

        Alias cap truong duoc xet truoc: "Đại học Bách khoa Hà Nội" -> `hust` (+ `bach_khoa`), alias nhom
        "đại học bách khoa" nam chong len doan da khop nen bi bo qua."""
        t = fold(text)
        if not t.strip():
            return []
        taken: list[tuple[int, int]] = []
        out: list[str] = []
        for a in self.aliases:
            start = 0
            while (i := t.find(a.folded, start)) >= 0:
                j = i + len(a.folded)
                start = i + 1
                if any(i < b and a0 < j - 1 for a0, b in taken):    # chong len doan da khop (bo khoang trang bien)
                    continue
                taken.append((i + 1, j - 1))
                for tag in [a.tag, *(self.groups_of.get(a.tag, []) if expand_groups else [])]:
                    if tag not in out:
                        out.append(tag)
        return out

    def name(self, tag: str) -> str:
        return self.names.get(tag, tag)


_SCHOOL_CTX_RE = re.compile(r" (?:uu tien|tot nghiep|sinh vien|cuu sinh vien|truong|dai hoc|dh|hoc vien|hv|"
                            r"university|graduated?|alumni|bang cap) ")


def school_context(text: str | None) -> bool:
    """Dong yeu cau JD co noi ve truong hoc khong ("Kinh nghiệm lĩnh vực bưu chính viễn thông" -> khong)."""
    return bool(_SCHOOL_CTX_RE.search(fold(text)))


# --------------------------------------------------------------------------- GPA


_GPA_WORD_RE = re.compile(r"\b(?:gpa|cpa|diem trung binh(?: tich luy)?|diem tb|dtb)\b")


# Thang 10 -> thang 4 theo moc xep loai (quy che dao tao dai hoc; TB kha 6,0 nam giua TB va Kha).
_TEN_TO_FOUR = ((0.0, 0.0), (5.0, 2.0), (7.0, 2.5), (8.0, 3.2), (9.0, 3.6), (10.0, 4.0))
_FOUR_TO_TEN = tuple((y, x) for x, y in _TEN_TO_FOUR)
# Xep loai -> can duoi tren thang 4.
_GRADES = {"xuat sac": 3.6, "excellent": 3.6, "gioi": 3.2, "very good": 3.2, "kha": 2.5, "good": 2.5,
           "trung binh kha": 2.25, "fairly good": 2.25, "average good": 2.25, "trung binh": 2.0, "average": 2.0}
_GRADE_NAMES = ((3.6, "Xuất sắc"), (3.2, "Giỏi"), (2.5, "Khá"), (2.25, "Trung bình khá"), (2.0, "Trung bình"))
_GRADE_RE = re.compile(rf"(?<![a-z])({'|'.join(sorted(_GRADES, key=len, reverse=True))})(?![a-z])")
# Van ban tu do: chi doc xep loai co tu dan ("loại Khá", "bằng Giỏi") - tranh "tiếng Anh khá".
_GRADE_CTX_RE = re.compile(r"(?<![a-z])(?:xep loai|loai|bang|hang)\s*:?\s*(xuat sac|trung binh kha|trung binh|gioi|kha)"
                           r"(?![a-z])")


def _interp(pts, x: float) -> float:
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1] if x > pts[-1][0] else pts[0][1]


def _to_frac(v: float, scale: float) -> float:
    if scale == 10.0:
        return _interp(_TEN_TO_FOUR, v) / 4.0
    if scale == 100.0:
        return _interp(_TEN_TO_FOUR, v / 10.0) / 4.0
    return v / scale


def _from_frac(frac: float, scale: float) -> float:
    if scale == 10.0:
        return _interp(_FOUR_TO_TEN, frac * 4.0)
    if scale == 100.0:
        return _interp(_FOUR_TO_TEN, frac * 4.0) * 10.0
    return frac * scale


def _grade(m: re.Match | None) -> tuple[float, float] | None:
    return (round(_GRADES[m.group(1)] / 4.0, 4), 0.0) if m else None


def gpa_from_text(text: str | None) -> tuple[float, float] | None:
    """Van ban tu do (mo ta hoc van CV, dong yeu cau JD): 'Tốt nghiệp loại Giỏi' -> (0.8, 0)."""
    return _grade(_GRADE_CTX_RE.search(strip_diacritics(nfc(text or "").lower())))


def parse_gpa(value) -> tuple[float, float] | None:
    """'3.2/4' -> (0.8, 4); '8,5' -> (0.85, 10); 3.6 -> (0.9, 4); 'Giỏi' -> (0.8, 0). Khong doc duoc -> None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        v, scale = float(value), None
    else:
        m = re.search(rf"{_NUM_RE}\s*(?:/|tren|trên|out of)\s*{_NUM_RE}", str(value), re.I)
        if m:
            v, scale = _num(m.group(1)), _num(m.group(2))
        else:
            m = re.search(_NUM_RE, str(value))
            if not m:
                return _grade(_GRADE_RE.search(strip_diacritics(nfc(str(value)).lower())))
            v, scale = _num(m.group(1)), None
    if scale is None:
        scale = 4.0 if v <= 4.0 else 10.0 if v <= 10.0 else 100.0 if v <= 100.0 else None
    if not scale or scale <= 0 or not 0 <= v <= scale:
        return None
    return round(_to_frac(v, scale), 4), scale


def gpa_requirement(text: str) -> tuple[float, float] | None:
    """Dong yeu cau JD: 'GPA từ 3.0/4 trở lên' -> (0.75, 4); 'Tốt nghiệp loại Khá trở lên' -> (0.625, 0).
    Dong khong nhac GPA / xep loai -> None."""
    t = strip_diacritics(nfc(text).lower())
    m = _GPA_WORD_RE.search(t)
    if m and (g := parse_gpa(t[m.end(): m.end() + 40])):
        return g
    return gpa_from_text(text)


def format_gpa(frac: float | None, scale: float | None) -> str | None:
    """(0.8, 4) -> '3,2/4'; (0.85, 10) -> '8,5/10'; (0.625, 0) -> 'loại Khá'."""
    if frac is None or scale is None:
        return None
    if scale == 0:
        v4 = frac * 4.0 + 1e-6
        return "loại " + next((n for g, n in _GRADE_NAMES if v4 >= g), _GRADE_NAMES[-1][1])
    v = _from_frac(frac, scale)
    s = (f"{v:.2f}".rstrip("0").rstrip(".") if scale <= 10 else f"{v:.0f}").replace(".", ",")
    return f"{s}/{scale:g}"


# --------------------------------------------------------------------------- ngoai ngu


@dataclass(frozen=True)
class LangScore:
    lang: str           # en | ja | ko | zh | fr | de
    test: str           # toeic | ielts | ... | cefr
    score: float
    cefr: float         # thang chung A1 = 1 ... C2 = 6
    text: str           # cach ghi de hien thi, vd "TOEIC 550"


@dataclass(frozen=True)
class _Test:
    key: str
    label: str
    lang: str
    pattern: re.Pattern
    lo: float
    hi: float
    anchors: tuple[tuple[float, float], ...]
    bare: re.Pattern | None = None     # cach ghi khong ten ky thi ("N2", "bậc 4"): chi doc khi dong noi ro ngon ngu
    alias: re.Pattern | None = None    # ten ky thi - de tim vi tri nhac den ngon ngu (lua chon "hoặc")


@dataclass
class LanguageTests:
    tests: list[_Test]
    lang_words: dict[str, list[str]]          # ma ngon ngu -> tu chi ngon ngu da fold ("tieng anh", "english")
    lang_names: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: str | Path) -> "LanguageTests":
        with Path(path).open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        tests = []
        for key, t in (data.get("tests") or {}).items():
            alias = "|".join(re.escape(fold(a).strip()) for a in t["aliases"])
            num = t.get("number", r"\d+(?:[.,]\d+)?")
            # "toeic 550", "toeic tu 550 tro len", "ielts >= 6.0", "jlpt n2", "550 toeic", "toeic 2023: 750" (bo nam)
            pat = re.compile(rf"(?<![a-z0-9])(?:{alias})(?:\s+(?:[a-z]+\s+){{0,3}}?)?\s*"
                             rf"(?:(?:19|20)\d\d\s+(?:[a-z]+\s+){{0,2}})?({num})(?![0-9])"
                             rf"|(?<![0-9.,])({num})\s+(?:diem\s+)?(?:{alias})(?![a-z0-9])")
            anchors = tuple(sorted((float(x), float(y)) for x, y in t["anchors"]))
            lo, hi = (float(x) for x in t["range"])
            bare = re.compile(rf"(?<![a-z0-9]){t['bare']}(?![a-z0-9])") if t.get("bare") else None
            tests.append(_Test(key, t.get("label", key.upper()), t["language"], pat, lo, hi, anchors, bare,
                               re.compile(rf"(?<![a-z0-9])(?:{alias})(?![a-z])")))
        words = {k: [fold(w).strip() for w in v["words"]] for k, v in (data.get("languages") or {}).items()}
        names = {k: v.get("name", k) for k, v in (data.get("languages") or {}).items()}
        return cls(tests, words, names)

    @staticmethod
    def _to_cefr(t: _Test, v: float) -> float:
        pts = ((t.lo, 0.0), *t.anchors, (t.hi, 6.0)) if t.anchors[0][1] < t.anchors[-1][1] else \
            ((t.lo, 6.0), *t.anchors, (t.hi, 0.0))
        pts = tuple(sorted(set(pts)))
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= v <= x1:
                return round(y0 + (y1 - y0) * (v - x0) / (x1 - x0), 4) if x1 > x0 else y1
        return pts[-1][1] if v > pts[-1][0] else pts[0][1]

    def langs_in(self, text_folded: str) -> list[str]:
        return [k for k, ws in self.lang_words.items() if any(f" {w} " in text_folded for w in ws)]

    def mentions(self, text_folded: str) -> list[tuple[int, str]]:
        """Vi tri nhac den ngon ngu (tu chi ngon ngu hoac ten ky thi) trong van ban da fold, theo thu tu."""
        out = [(m.start(), k) for k, ws in self.lang_words.items() for w in ws
               for m in re.finditer(re.escape(f" {w} "), text_folded)]
        out += [(m.start(), t.lang) for t in self.tests if t.alias for m in t.alias.finditer(text_folded)]
        return sorted(out)

    def scores(self, text: str | None, lang_hint: str | None = None) -> list[LangScore]:
        """Moi diem ngoai ngu doc duoc trong van ban. `lang_hint`: ngon ngu cua dong (vd truong `language` cua CV)
        - can cho cach ghi CEFR tron ("B2"); khong co thi lay tu chi ngon ngu trong chinh van ban."""
        t = fold(text)
        if not t.strip():
            return []
        out: list[LangScore] = []
        langs = [lang_hint] if lang_hint else self.langs_in(t)
        for test in self.tests:
            hits = [m.group(1) or m.group(2) for m in test.pattern.finditer(t)]
            if not hits and test.bare is not None and test.lang in langs:
                hits = [m.group(1) for m in test.bare.finditer(t)]
            for raw in hits:
                v = _num(raw)
                if not test.lo <= v <= test.hi:
                    continue
                label = test.label.format(raw) if "{}" in test.label else f"{test.label} {raw}"
                out.append(LangScore(test.lang, test.key, v, self._to_cefr(test, v), label))
        if len(langs) == 1:
            for m in _CEFR_RE.finditer(t):
                level = _CEFR_BASE[m.group(1)] + int(m.group(2)) - 1
                out.append(LangScore(langs[0], "cefr", float(level), float(level), (m.group(1) + m.group(2)).upper()))
        return out

    def lang_of(self, text: str | None) -> str | None:
        langs = self.langs_in(fold(text))
        return langs[0] if len(langs) == 1 else None

    def name(self, lang: str) -> str:
        return self.lang_names.get(lang, lang)


_OR_RE = re.compile(r" (?:hoac|or|hay) ")


def _alt_links(line: str, tests: LanguageTests) -> list[tuple[str, str]]:
    """Cap ngon ngu thay the nhau tren mot dong: ngon ngu nhac CUOI truoc "hoặc" khac ngon ngu nhac DAU sau no.
    "TOEIC 600 hoặc tiếng Nhật N3" -> (en, ja); "TOEIC 550 hoặc IELTS 5.0, tiếng Nhật N3 là lợi thế" -> khong."""
    t = fold(line)
    ms = tests.mentions(t)
    out = []
    for m in _OR_RE.finditer(t):
        left = [lang for pos, lang in ms if pos <= m.start()]
        right = [lang for pos, lang in ms if pos >= m.end() - 1]
        if left and right and left[-1] != right[0]:
            out.append((left[-1], right[0]))
    return out


def language_requirements(lines: list[str], tests: LanguageTests) -> list[dict]:
    """Dong yeu cau JD -> [{lang, cefr, text[, alt]}], moi ngon ngu mot muc. Nhieu cach dat cung ngon ngu
    ("TOEIC 550 hoặc IELTS 5.0") -> lay muc THAP nhat trong cac lua chon. Lua chon giua cac ngon ngu ("TOEIC 600 hoặc
    tiếng Nhật N3") -> cac muc mang cung `alt` (so nhom); C4 lay muc tot nhat trong nhom."""
    best: dict[str, LangScore] = {}
    groups: list[set[str]] = []
    for line in lines:
        for s in tests.scores(line):
            if s.lang not in best or s.cefr < best[s.lang].cefr:
                best[s.lang] = s
        for a, b in _alt_links(line, tests):
            merged, rest = {a, b}, []
            for g in groups:
                if g & merged:
                    merged |= g
                else:
                    rest.append(g)
            groups = [*rest, merged]
    groups = [g for g in (g & set(best) for g in groups) if len(g) > 1]
    out = []
    for s in best.values():
        d = {"lang": s.lang, "cefr": s.cefr, "text": s.text}
        k = next((i for i, g in enumerate(groups) if s.lang in g), None)
        if k is not None:
            d["alt"] = k
        out.append(d)
    return out


def cv_language_scores(cv: dict, tests: LanguageTests) -> list[LangScore]:
    """CV: `languages[{language, note}]` (hoac chuoi) + `certificates[]`. Bo trung (cung ky thi, cung diem)."""
    out: list[LangScore] = []
    for item in cv.get("languages") or []:
        if isinstance(item, dict):
            lang_text = item.get("language") or item.get("name") or ""
            rest = " ".join(str(v) for k, v in item.items() if k not in ("language", "name") and v)
            hint = tests.lang_of(lang_text)
            out += tests.scores(f"{lang_text} {rest}", hint)
        elif isinstance(item, str):
            out += tests.scores(item)
    for c in cv.get("certificates") or []:
        text = " ".join(str(v) for v in c.values() if v) if isinstance(c, dict) else str(c)
        out += [s for s in tests.scores(text) if s.test != "cefr" or tests.lang_of(text)]
    seen, uniq = set(), []
    for s in out:
        if (s.lang, s.test, s.score) not in seen:
            seen.add((s.lang, s.test, s.score))
            uniq.append(s)
    return uniq
