"""B5. Yeu cau dang metadata + phan loai tung dong yeu cau (thiet ke 05 B5).

`kind` cua mot dong (thu tu uu tien): years -> degree -> language -> skill_only -> text.
- `skill_only`: sau khi bo cac ky nang LOAI `technology` da gan ma va cac tu noi ("thành thạo",
  "và"...) thi khong con gi. Ky nang loai `concept` KHONG bi bo: "Hiểu biết về microservices" la
  yeu cau ve hieu biet -> `text` (cham bang BERTScore, feature B5) - khop vi du cua thiet ke.
"""

from __future__ import annotations

import re

from cvmatch.shared.text_tools.education_and_languages import gpa_requirement, language_requirements, parse_gpa, school_context
from cvmatch.shared.text_tools.normalize import normalize, to_raw
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext, RequirementItem

_NUM = r"(\d+(?:[.,]\d+)?)"
_YEARS_WORD = r"(?:năm|nam|years?|yrs?)"
_MONTHS_WORD = r"(?:tháng|thang|months?|mos?)"
_UNIT = rf"({_YEARS_WORD}|{_MONTHS_WORD})\b"
_RANGE_RE = re.compile(rf"(?<![\w.,]){_NUM}\s*(?:{_UNIT}\s*)?(?:[-–—~]|đến|den|to)\s*{_NUM}\+?\s*{_UNIT}")
_AMOUNT = rf"{_NUM}\s*\+?\s*{_UNIT}"
_MIN_RE = re.compile(
    rf"\b(?:tối thiểu|toi thieu|ít nhất|it nhat|trên|hơn|từ|tu|at least|minimum|min|over|more than)\s+{_AMOUNT}"
    rf"|(?<![\w.,]){_NUM}\s*\+\s*{_UNIT}"
    rf"|(?<![\w.,]){_AMOUNT}(?=\s+(?:kinh nghiệm|kinh nghiem|kn|experience|làm việc))")
_BARE_RE = re.compile(rf"(?<![\w.,]){_AMOUNT}")
_TENURE_CUE = re.compile(r"\b(?:kinh nghiệm|kinh nghiem|experience|làm việc|lam viec|working)\b")
_YEARS_KIND_RE = re.compile(rf"\d\s*\+?\s*{_UNIT}.*?(?:kinh nghiệm|kinh nghiem|experience|làm việc)"
                            rf"|(?:kinh nghiệm|kinh nghiem|experience).*?\d\s*\+?\s*{_UNIT}")
_DEGREE_RE = re.compile(r"tốt nghiệp|bằng (?:cấp|đại học|cao đẳng|cử nhân|kỹ sư)|đại học|cao đẳng|"
                        r"cử nhân|thạc sĩ|degree|bachelor|master'?s?|graduated")
_IT_MAJOR_RE = re.compile(r"cntt|công nghệ thông tin|khoa học máy tính|kỹ thuật phần mềm|"
                          r"\bit\b|computer science|software engineering|liên quan|related")
_LANG_RE = re.compile(r"tiếng (?:anh|nhật|hàn|trung|pháp|đức)|toeic|ielts|toefl|jlpt|topik|hsk|"
                      r"\benglish\b|japanese|ngoại ngữ")
_FILLER = {
    "thành", "thạo", "sử", "dụng", "tốt", "có", "kinh", "nghiệm", "làm", "việc", "với", "và", "hoặc",
    "hay", "các", "công", "nghệ", "ngôn", "ngữ", "framework", "frameworks", "lập", "trình", "như", "là",
    "một", "lợi", "thế", "ưu", "tiên", "biết", "nắm", "vững", "về", "trong", "cơ", "bản", "tối",
    "thiểu", "ít", "nhất", "ít", "nhiều", "cao", "khả", "năng", "được", "đã", "từng", "quen", "thuộc",
    "proficient", "in", "with", "and", "or", "experience", "experienced", "knowledge", "of", "using",
    "good", "strong", "familiar", "plus", "is", "a", "the", "skills", "skill", "tools", "etc",
}
_WORD_RE = re.compile(r"[^\W\d_]+|\d+", re.UNICODE)


def _in_years(value: str, unit: str) -> float:
    years = float(value.replace(",", "."))
    return years / 12 if re.fullmatch(_MONTHS_WORD, unit) else years


def parse_year_span(text_norm: str, *, bare: bool = False) -> tuple[float, float | None, int] | None:
    """Doc khoang nam va vi tri sau don vi cuoi de tach phan mo ta kinh nghiem."""
    if m := _RANGE_RE.search(text_norm):
        a, first_unit, b, last_unit = m.groups()
        lo, hi = sorted((_in_years(a, first_unit or last_unit), _in_years(b, last_unit)))
        return lo, hi, m.end()
    m = _MIN_RE.search(text_norm)
    if m is None and bare:
        m = _BARE_RE.search(text_norm)
        if m and re.fullmatch(_MONTHS_WORD, m[2]) and not _TENURE_CUE.search(text_norm):
            return None
    if m is None:
        return None
    value, unit = (g for g in m.groups() if g is not None)
    return _in_years(value, unit), None, m.end()


def parse_years(text: str, *, bare: bool = False) -> tuple[float | None, float | None]:
    span = parse_year_span(normalize(text), bare=bare)
    return (span[0], span[1]) if span else (None, None)


def classify(text_norm: str, context: PrepContext) -> str:
    if _YEARS_KIND_RE.search(text_norm) or _RANGE_RE.search(text_norm):
        return "years"
    if _DEGREE_RE.search(text_norm):
        return "degree"
    if _LANG_RE.search(text_norm):
        return "language"
    matches = context.matcher.find(text_norm)
    tech = [mt for mt in matches if context.snapshot.skills[mt.skill_id].type == "technology"]
    if tech:
        rest = text_norm
        for mt in sorted(tech, key=lambda x: x.start, reverse=True):
            rest = rest[:mt.start] + " " + rest[mt.end:]
        if all(w in _FILLER for w in _WORD_RE.findall(rest)):
            return "skill_only"
    return "text"


def _level_alias(text, context: PrepContext, *, word: bool = False) -> int | None:
    aliases = context.settings.prep.level_aliases
    folded = normalize(str(text or "")).strip()
    if not word:
        return aliases.get(folded)
    for alias in sorted(aliases, key=len, reverse=True):
        if re.search(rf"(?<![\w-]){re.escape(alias)}(?![\w-])", folded):
            return aliases[alias]
    return None


def read_jd_requirements(record: JdRecord, context: PrepContext) -> JdRecord:
    raw, norm = record.raw_json, record.norm_json or {}
    items = []
    for line in raw.get("requirements") or []:
        text_raw = to_raw(line, keep_newlines=False)
        if not text_raw:
            continue
        text = normalize(text_raw)
        items.append(RequirementItem(idx=len(items), text=text, text_raw=text_raw, kind=classify(text, context)))
    record.requirement_items = items

    meta = record.meta
    meta.location = norm.get("location") if raw.get("location") else None
    meta.work_mode = norm.get("work_mode") or None
    meta.min_years, meta.max_years = raw.get("min_years"), raw.get("max_years")
    if meta.min_years is None or meta.max_years is None:
        for it in items:
            if it.kind != "years":
                continue
            lo, hi = parse_years(it.text)
            if meta.min_years is None and lo is not None:
                meta.min_years = lo
            if meta.max_years is None and hi is not None:
                meta.max_years = hi
    level, role, _ = context.lookup.parse_title(raw.get("title"))
    # M12 D-2: cap bac gui rieng truoc, chuc danh sau; alias ngoai KB (prep.level_aliases) cho ca hai
    explicit = _level_alias(raw.get("level"), context) if raw.get("level") else None
    if raw.get("level") and explicit is None:
        explicit, _ = context.lookup.split_title(raw["level"])
    if explicit is not None:
        level = explicit
    elif level is None:
        level = _level_alias(raw.get("title"), context, word=True)
    meta.level_rank = level
    meta.role_group = raw.get("role_group") or role

    edu = normalize(raw.get("edu_required") or "") or None
    if edu in ("none", "it_related", "any_degree"):
        meta.edu_required = edu
    else:
        degree_lines = [it.text for it in items if it.kind == "degree"]
        if degree_lines:
            meta.edu_required = "it_related" if any(_IT_MAJOR_RE.search(t) for t in degree_lines) else "any_degree"
    _credentials(record, context, [it.text_raw for it in items])
    return record


def _as_lines(v) -> list[str]:
    if v is None:
        return []
    return [str(x) for x in v] if isinstance(v, list) else [str(v)]


def _credentials(record: JdRecord, context: PrepContext, lines: list[str]) -> None:
    """S09: truong uu tien, GPA toi thieu, ngoai ngu. Truong rieng cua JD duoc uu tien hon dong yeu cau."""
    raw, meta = record.raw_json, record.meta
    if context.schools is not None:
        # Phia JD khong mo rong truong sang nhom: "Bách khoa Hà Nội" chi la hust. Dong yeu cau tu do chi doc khi co tu
        # ngu canh truong hoc ("Kinh nghiệm lĩnh vực bưu chính viễn thông" khong phai "ưu tiên PTIT").
        explicit = _as_lines(raw.get("school_required"))
        tags: list[str] = []
        for line in explicit or [x for x in lines if school_context(x)]:
            if line.strip() in context.schools.names:          # gui thang ma truong / nhom, vd "hust"
                tags.append(line.strip())
            tags += context.schools.tags(line, expand_groups=False)
        meta.school_tags = list(dict.fromkeys(tags)) or None
        g = raw.get("gpa_min")
        gpa = parse_gpa(g) if g not in (None, "") else next(
            (x for x in (gpa_requirement(line) for line in lines) if x), None)
        meta.gpa_min, meta.gpa_min_scale = gpa if gpa else (None, None)
    if context.language_tests is not None:
        req = language_requirements(_as_lines(raw.get("language_required")) or
                                    [line for line in lines if context.language_tests.scores(line)], context.language_tests)
        meta.lang_req = req or None
