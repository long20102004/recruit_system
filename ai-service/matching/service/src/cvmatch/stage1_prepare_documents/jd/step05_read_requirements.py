"""Bước 5 của luồng JD: đọc các dòng yêu cầu -> thông tin có cấu trúc (số năm, cấp bậc, bằng cấp, GPA, ngoại ngữ...).

Mỗi dòng được phân loại (theo thứ tự ưu tiên): years (số năm) -> degree (bằng cấp) -> language (ngoại ngữ) ->
skill_only (chỉ liệt kê kỹ năng) -> text (câu chữ khác).
- `skill_only`: bỏ các công nghệ đã nhận diện và các từ nối ("thành thạo", "và"...) mà không còn gì.
  Kỹ năng loại khái niệm KHÔNG bị bỏ: "Hiểu biết về microservices" là yêu cầu hiểu biết -> `text` (so bằng BERTScore).

Ví dụ: "Tối thiểu 2 năm kinh nghiệm Java" -> years, min_years = 2; "Thành thạo Java, Spring Boot" -> skill_only.
"""

from __future__ import annotations

import re

from cvmatch.shared.text_tools.education_and_languages import gpa_requirement, language_requirements, parse_gpa, school_context
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics, to_raw
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext, RequirementItem
from cvmatch.stage1_prepare_documents.jd.step07_text_patterns import PREFERRED_CLAUSE, UPPER_BOUND

_NUM = r"(\d+(?:[.,]\d+)?)"
_YEARS_WORD = r"(?:năm|nam|years?|yrs?)"
_MONTHS_WORD = r"(?:tháng|thang|months?|mos?)"
_UNIT = rf"({_YEARS_WORD}|{_MONTHS_WORD})\b"
# "2-3 năm", "6 tháng đến 1 năm"
_RANGE_RE = re.compile(rf"(?<![\w.,]){_NUM}\s*(?:{_UNIT}\s*)?(?:[-–—~]|đến|den|to)\s*{_NUM}\+?\s*{_UNIT}")
_AMOUNT = rf"{_NUM}\s*\+?\s*{_UNIT}"
# "tối thiểu 2 năm", "3+ năm", "2 năm kinh nghiệm"
MIN_YEARS_PATTERN = re.compile(
    rf"\b(?:tối thiểu|toi thieu|ít nhất|it nhat|trên|hơn|từ|tu|at least|minimum|min|over|more than)\s+{_AMOUNT}"
    rf"|(?<![\w.,]){_NUM}\s*\+\s*{_UNIT}"
    rf"|(?<![\w.,]){_AMOUNT}(?=\s+(?:kinh nghiệm|kinh nghiem|kn|experience|làm việc))")
_BARE_RE = re.compile(rf"(?<![\w.,]){_AMOUNT}")
_NEXT_DURATION = re.compile(
    rf"(?:(?!(?<=\d)[,.](?=\d))[,;.]\s*|\s+(?:và|and)\s+)(?:trong đó\s+)?"
    rf"(?={MIN_YEARS_PATTERN.pattern}|{_RANGE_RE.pattern}|{_AMOUNT})", re.I)
_TENURE_CUE = re.compile(r"\b(?:kinh nghiệm|kinh nghiem|experience|làm việc|lam viec|working)\b")
_YEARS_KIND_RE = re.compile(rf"\d\s*\+?\s*{_UNIT}.*?(?:kinh nghiệm|kinh nghiem|experience|làm việc)"
                            rf"|(?:kinh nghiệm|kinh nghiem|experience).*?\d\s*\+?\s*{_UNIT}")
_DEGREE_RE = re.compile(r"tốt nghiệp|bằng (?:cấp|đại học|cao đẳng|cử nhân|kỹ sư)|đại học|cao đẳng|"
                        r"cử nhân|thạc sĩ|degree|bachelor|master'?s?|graduated")
_IT_MAJOR_RE = re.compile(r"cntt|công nghệ thông tin|khoa học máy tính|kỹ thuật phần mềm|"
                          r"\bit\b|computer science|software engineering|liên quan|related")
_LANG_RE = re.compile(r"tiếng (?:anh|nhật|hàn|trung|pháp|đức)|toeic|ielts|toefl|jlpt|topik|hsk|"
                      r"\benglish\b|japanese|ngoại ngữ")
# Từ nối / từ bổ nghĩa không mang yêu cầu riêng (để nhận ra dòng "chỉ liệt kê kỹ năng")
_FILLER = {
    "thành", "thạo", "sử", "dụng", "tốt", "có", "kinh", "nghiệm", "làm", "việc", "với", "và", "hoặc",
    "hay", "các", "công", "nghệ", "ngôn", "ngữ", "framework", "frameworks", "lập", "trình", "như", "là",
    "một", "lợi", "thế", "ưu", "tiên", "biết", "nắm", "vững", "về", "trong", "cơ", "bản", "tối",
    "thiểu", "ít", "nhất", "ít", "nhiều", "cao", "khả", "năng", "được", "đã", "từng", "quen", "thuộc",
    "proficient", "in", "with", "and", "or", "experience", "experienced", "knowledge", "of", "using",
    "good", "strong", "familiar", "plus", "is", "a", "the", "skills", "skill", "tools", "etc",
}
# Ô "Cấp bậc" của form đăng tin có giá trị không nằm trong KB. Chỉ áp cho ô này, không áp cho chức danh ("Project
# Manager" là nghề, không phải cấp bậc).
_FORM_LEVELS = {"manager": 5}
_WORD_RE = re.compile(r"[^\W\d_]+|\d+", re.UNICODE)


def _in_years(value: str, unit: str) -> float:
    """("6", "tháng") -> 0.5 năm."""
    years = float(value.replace(",", "."))
    return years / 12 if re.fullmatch(_MONTHS_WORD, unit) else years


def duration_clauses(raw: str):
    """Chỉ tách khi cả hai vế đều có mốc thời gian."""
    start = 0
    for joint in _NEXT_DURATION.finditer(raw):
        left = raw[start:joint.start()]
        if parse_year_span(normalize(left), bare=True):
            yield left.strip()
            start = joint.end()
    yield raw[start:].strip()


def parse_year_span(text_norm: str, *, bare: bool = False) -> tuple[float, float | None, int] | None:
    """Đọc khoảng số năm -> (tối thiểu, tối đa hoặc None, vị trí ngay sau đơn vị cuối).

    Vị trí trả về để nơi gọi lấy phần chữ phía sau ("3 năm | Java backend").
    `bare=True`: chấp nhận cả số năm đứng trơn ("2 năm") khi không có từ "tối thiểu" / "kinh nghiệm".
    """
    if match := _RANGE_RE.search(text_norm):
        low_value, first_unit, high_value, last_unit = match.groups()
        low, high = sorted((_in_years(low_value, first_unit or last_unit), _in_years(high_value, last_unit)))
        return low, high, match.end()
    match = MIN_YEARS_PATTERN.search(text_norm)
    if match is None and bare:
        match = _BARE_RE.search(text_norm)
        # "6 tháng" đứng trơn không có từ kinh nghiệm (vd "thử việc 2 tháng") -> không phải yêu cầu kinh nghiệm
        if match and re.fullmatch(_MONTHS_WORD, match[2]) and not _TENURE_CUE.search(text_norm):
            return None
    if match is None or UPPER_BOUND.search(strip_diacritics(text_norm[:match.start()])):
        return None
    value, unit = (g for g in match.groups() if g is not None)
    return _in_years(value, unit), None, match.end()


def parse_years(text: str, *, bare: bool = False) -> tuple[float | None, float | None]:
    span = parse_year_span(normalize(text), bare=bare)
    return (span[0], span[1]) if span else (None, None)


def classify(text_norm: str, context: PrepContext) -> str:
    """Loại của một dòng yêu cầu (xem đầu file)."""
    if _YEARS_KIND_RE.search(text_norm) or _RANGE_RE.search(text_norm):
        return "years"
    if _DEGREE_RE.search(text_norm):
        return "degree"
    if _LANG_RE.search(text_norm):
        return "language"
    matches = context.matcher.find(text_norm)
    technologies = [m for m in matches if context.snapshot.skills[m.skill_id].type == "technology"]
    if technologies:
        rest = text_norm
        for match in sorted(technologies, key=lambda x: x.start, reverse=True):   # cắt từ cuối để vị trí không lệch
            rest = rest[:match.start] + " " + rest[match.end:]
        if all(word in _FILLER for word in _WORD_RE.findall(rest)):
            return "skill_only"
    return "text"


def _level_alias(text, context: PrepContext, *, word: bool = False) -> int | None:
    """Cấp bậc theo bảng `level_aliases` của cấu hình. `word=True`: tìm trong chuỗi thay vì so cả chuỗi."""
    aliases = context.settings.prep.level_aliases
    folded = normalize(str(text or "")).strip()
    if not word:
        return aliases.get(folded)
    for alias in sorted(aliases, key=len, reverse=True):
        if re.search(rf"(?<![\w-]){re.escape(alias)}(?![\w-])", folded):
            return aliases[alias]
    return None


def read_jd_requirements(record: JdRecord, context: PrepContext) -> JdRecord:
    raw, normalized = record.raw_json, record.norm_json or {}
    items = []
    for line in raw.get("requirements") or []:
        text_raw = to_raw(line, keep_newlines=False)
        if not text_raw:
            continue
        text = normalize(text_raw)
        items.append(RequirementItem(idx=len(items), text=text, text_raw=text_raw, kind=classify(text, context)))
    record.requirement_items = items

    meta = record.meta
    meta.location = normalized.get("location") if raw.get("location") else None
    meta.work_mode = normalized.get("work_mode") or None
    # số năm: trường riêng của JD được ưu tiên; thiếu thì đọc từ dòng yêu cầu loại "years"
    meta.min_years, meta.max_years = raw.get("min_years"), raw.get("max_years")
    if meta.min_years is None or meta.max_years is None:
        for item in items:
            if item.kind != "years":
                continue
            low, high = parse_years(PREFERRED_CLAUSE.split(item.text, maxsplit=1)[0])
            if meta.min_years is None and low is not None:
                meta.min_years = low
            if meta.max_years is None and high is not None:
                meta.max_years = high
    level, role, _ = context.lookup.parse_title(raw.get("title"))
    # cấp bậc: trường `level` gửi riêng được ưu tiên, sau đó mới tới chức danh; bảng level_aliases dùng cho cả hai
    explicit = _level_alias(raw.get("level"), context) if raw.get("level") else None
    if raw.get("level") and explicit is None:
        explicit, _ = context.lookup.split_title(raw["level"])
        if explicit is None:
            explicit = _FORM_LEVELS.get(normalize(str(raw["level"])).strip())
    if explicit is not None:
        level = explicit
    elif level is None:
        level = _level_alias(raw.get("title"), context, word=True)
    meta.level_rank = level
    meta.role_group = raw.get("role_group") or role

    education = normalize(raw.get("edu_required") or "") or None
    if education in ("none", "it_related", "any_degree"):
        meta.edu_required = education
    else:
        degree_lines = [item.text for item in items if item.kind == "degree"]
        if degree_lines:
            meta.edu_required = "it_related" if any(_IT_MAJOR_RE.search(t) for t in degree_lines) else "any_degree"
    _credentials(record, context, [item.text_raw for item in items])
    return record


def _as_lines(value) -> list[str]:
    if value is None:
        return []
    return [str(x) for x in value] if isinstance(value, list) else [str(value)]


def _credentials(record: JdRecord, context: PrepContext, lines: list[str]) -> None:
    """Trường ưu tiên, GPA tối thiểu, ngoại ngữ. Trường riêng của JD được ưu tiên hơn dòng yêu cầu."""
    raw, meta = record.raw_json, record.meta
    if context.schools is not None:
        # Phía JD không mở rộng trường sang nhóm: "Bách khoa Hà Nội" chỉ là hust. Dòng yêu cầu tự do chỉ được đọc khi có
        # từ gợi ý trường học ("Kinh nghiệm lĩnh vực bưu chính viễn thông" không phải "ưu tiên PTIT").
        explicit = _as_lines(raw.get("school_required"))
        tags: list[str] = []
        for line in explicit or [x for x in lines if school_context(x)]:
            if line.strip() in context.schools.names:          # gửi thẳng mã trường / nhóm, vd "hust"
                tags.append(line.strip())
            tags += context.schools.tags(line, expand_groups=False)
        meta.school_tags = list(dict.fromkeys(tags)) or None
        gpa_field = raw.get("gpa_min")
        gpa = parse_gpa(gpa_field) if gpa_field not in (None, "") else next(
            (x for x in (gpa_requirement(line) for line in lines) if x), None)
        meta.gpa_min, meta.gpa_min_scale = gpa if gpa else (None, None)
    if context.language_tests is not None:
        explicit_languages = _as_lines(raw.get("language_required"))
        language_lines = explicit_languages or [line for line in lines if context.language_tests.scores(line)]
        rows = language_requirements(language_lines, context.language_tests)
        meta.lang_req = [row for row in rows if row["cefr"] is not None] or None
