"""Create grounded synthetic variants of v7 CV training examples."""

import copy
import random
import re
import unicodedata

from training.label_check import schema_errors, ungrounded

# Exact whole-line headings only; unknown headings cannot establish a boundary.
HEADINGS = {
    "experience": ("EXPERIENCE", "WORK EXPERIENCE", "KINH NGHIỆM", "KINH NGHIỆM LÀM VIỆC"),
    "education": ("EDUCATION", "HỌC VẤN"),
    "skills": ("SKILLS", "KỸ NĂNG"),
    "personal_projects": ("PROJECTS", "PERSONAL PROJECTS", "DỰ ÁN"),
    "certificates": ("CERTIFICATES", "CERTIFICATIONS", "CHỨNG CHỈ"),
    "honours": ("AWARDS", "HONOURS", "HONORS", "ACHIEVEMENTS", "GIẢI THƯỞNG", "THÀNH TÍCH"),
    "languages": ("LANGUAGES", "NGOẠI NGỮ"),
    "objective": ("OBJECTIVE", "SUMMARY", "MỤC TIÊU", "GIỚI THIỆU"),
    "other": ("ACTIVITIES", "INTERESTS", "REFERENCES", "HOẠT ĐỘNG", "SỞ THÍCH", "NGƯỜI THAM CHIẾU"),
}
_TRANSLATE = {
    "experience": ("EXPERIENCE", "KINH NGHIỆM LÀM VIỆC"),
    "education": ("EDUCATION", "HỌC VẤN"),
    "skills": ("SKILLS", "KỸ NĂNG"),
    "personal_projects": ("PROJECTS", "DỰ ÁN"),
    "certificates": ("CERTIFICATES", "CHỨNG CHỈ"),
    "honours": ("AWARDS", "GIẢI THƯỞNG"),
    "languages": ("LANGUAGES", "NGOẠI NGỮ"),
    "objective": ("OBJECTIVE", "MỤC TIÊU"),
    "other": ("ACTIVITIES", "HOẠT ĐỘNG"),
}
_LOOKUP = {heading.casefold(): key for key, headings in HEADINGS.items() for heading in headings}
_WORDS = ("Vanh", "Thuy", "Loc", "Khai", "Phong", "Trieu", "Nhat", "Kien", "Quyen", "Bach")
_SURNAMES = ("Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ",
             "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý")
_MIDDLES = ("Văn", "Thị", "Minh", "Ngọc", "Thanh", "Quốc", "Gia", "Anh",
            "Đức", "Hồng", "Khánh", "Bảo", "Tuấn", "Hoài", "Phương", "Nhật")
_GIVEN = ("An", "Bình", "Chi", "Dũng", "Giang", "Hà", "Huy", "Khôi",
          "Lan", "Linh", "Mai", "Nam", "Phúc", "Quân", "Trang", "Vy")
_COMMON = {
    "school": set("university college academy institute of and technology engineering science "
                  "đại học học viện trường cao đẳng công nghệ kỹ thuật khoa".split()),
    "company": set("jsc co ltd company corporation corp group software technology technologies "
                   "solutions solution limited công ty tnhh cổ phần tập đoàn công nghệ".split()),
    "name": set("website web app application system management platform e commerce ecommerce "
                "mobile online project ứng dụng hệ thống quản lý dự án thương mại điện tử".split()),
}
_COMMON["school"] |= _COMMON["company"]
_COMMON["company"] = _COMMON["school"].copy()
_COMMON_KEEP = set("nghề đại học viện quốc gia thành phố city national international "
                   "polytechnic school high vocational center centre joint stock vietnam việt nam".split())
for _words in _COMMON.values():
    _words.update(_COMMON_KEEP)


def _ascii(value):
    return "".join(c for c in unicodedata.normalize("NFD", value.replace("đ", "d").replace("Đ", "D"))
                   if unicodedata.category(c) != "Mn")


def _proper_name(value, kind, rng, forbidden, text):
    """Replace name-bearing tokens, retaining generic words and punctuation."""
    separator = re.search(r" - | – | \| |:", value) if kind == "name" else None
    if kind == "name" and not separator:
        return None
    end = separator.start() if separator else len(value)
    normalized_text = unicodedata.normalize("NFC", text).casefold()
    forbidden = {unicodedata.normalize("NFC", item).casefold() for item in forbidden}
    parts = []
    replaced = False
    used = set()
    i = 0
    while i < end:
        if not unicodedata.category(value[i]).startswith("L"):
            parts.append(value[i])
            i += 1
            continue
        j = i + 1
        while j < end and unicodedata.category(value[j])[0] in ("L", "M"):
            j += 1
        token = value[i:j]
        normalized = unicodedata.normalize("NFC", token).casefold()
        eligible = normalized not in _COMMON[kind]
        if eligible:
            for _ in range(100):
                word = rng.choice(_WORDS) + rng.choice(_WORDS).lower()
                candidate = word.upper() if token.isupper() else word.lower() if token.islower() else word.title()
                folded = candidate.casefold()
                if folded not in normalized_text and all(folded not in item for item in forbidden) and folded not in used:
                    parts.append(candidate)
                    used.add(folded)
                    replaced = True
                    break
            else:
                return None
        else:
            parts.append(token)
        i = j
    return "".join(parts) + value[end:] if replaced else None


def _replacement(old, kind, rng, forbidden=frozenset(), text=""):
    word = rng.choice(_WORDS) + rng.choice(_WORDS).lower()
    token = _ascii(word).lower() + str(rng.randrange(10, 10000))
    if kind == "full_name":
        name = " ".join((rng.choice(_SURNAMES), rng.choice(_MIDDLES), rng.choice(_GIVEN)))
        if old.isascii():
            name = _ascii(name)
        return name.upper() if old.isupper() else name.lower() if old.islower() else name.title()
    if kind == "email":
        return f"{token}@gmail.com"
    if kind == "phone":
        digits = rng.choice(("03", "05", "07", "08", "09")) + f"{rng.randrange(100000000):08d}"
        groups = re.findall(r"\d+|[ .]+", old)
        if "".join(groups) == old and sum(len(g) for g in groups if g.isdigit()) == 10:
            pos = 0
            result = []
            for group in groups:
                if group.isdigit():
                    result.append(digits[pos:pos + len(group)])
                    pos += len(group)
                else:
                    result.append(group)
            return "".join(result)
        return digits
    if kind == "github_url":
        prefix = re.match(r"(?i)^(?:https?://)?github\.com/", old)
        return prefix.group() + token if prefix else None
    return _proper_name(old, kind, rng, forbidden, text)


def _sections(lines):
    result = []
    for index, line in enumerate(lines):
        heading = line.strip().rstrip(":").strip()
        if len(heading) < 40 and heading.casefold() in _LOOKUP:
            result.append((index, _LOOKUP[heading.casefold()]))
    return result


def _pattern(value):
    return re.compile(r"(?<!\w)" + re.escape(value) + r"(?!\w)")


def _replace(value, pattern, replacement):
    if isinstance(value, str):
        return pattern.sub(lambda _: replacement, value)
    if isinstance(value, list):
        return [_replace(item, pattern, replacement) for item in value]
    if isinstance(value, dict):
        return {key: _replace(item, pattern, replacement) for key, item in value.items()}
    return value


def _swap(text, label, rng, forbidden):
    targets = [(v, k) for k, v in label["personal_info"].items()
               if k in ("full_name", "email", "phone", "github_url")]
    for section, field in (("experience", "company"), ("education", "school"), ("personal_projects", "name")):
        targets.extend((item[field], field) for item in label[section])
    forbidden = {value.casefold() for value in forbidden}
    replacements = {}
    for old, kind in sorted(targets, key=lambda item: len(item[0]) if isinstance(item[0], str) else 0, reverse=True):
        if not isinstance(old, str) or len(old) < 3 or not _pattern(old).search(text):
            continue
        if old in replacements:
            continue
        for _ in range(100):
            new = _replacement(old, kind, rng, forbidden, text)
            if new is None:
                break
            if (new.casefold() not in forbidden and new.casefold() not in text.casefold()
                    and new.casefold() not in {v.casefold() for v in replacements.values()}):
                replacements[old] = new
                break
    if replacements:
        pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(old) for old in replacements) + r")(?!\w)")
        def replace(value):
            if isinstance(value, str):
                return pattern.sub(lambda match: replacements[match.group()], value)
            if isinstance(value, list):
                return [replace(item) for item in value]
            if isinstance(value, dict):
                return {key: replace(item) for key, item in value.items()}
            return value
        yield replace(text), replace(label)


def _drop(text, label, rng):
    def compact(value):
        # Match label_check's bullet/whitespace handling, also folding accents.
        cleaned = re.sub(r"^[\-•«*●–▪➢→>+o]\s*", "", value)
        return re.sub(r"\s+", "", _ascii(cleaned).casefold())

    anchor_fields = {
        "experience": ("company", "job_title"),
        "personal_projects": ("name", "github_url"),
        "languages": ("language",),
    }
    lines = text.splitlines(keepends=True)
    sections = _sections(lines)
    candidates = []
    for n, (start, key) in enumerate(sections):
        if key in ("personal_projects", "certificates", "honours", "languages", "experience") and label[key]:
            # Repeated headings do not identify a complete labeled section.
            if sum(k == key for _, k in sections) == 1:
                end = sections[n + 1][0] if n + 1 < len(sections) else len(lines)
                candidates.append((start, end, key, None))
    header_end = sections[0][0] if sections else len(lines)
    for index, line in enumerate(lines[:header_end]):
        fields = [key for key, value in label["personal_info"].items()
                  if isinstance(value, str) and value and value in line]
        if fields:
            candidates.append((index, index + 1, "personal_info", fields))
    rng.shuffle(candidates)
    for start, end, key, fields in candidates:
        if fields is not None:
            anchors = [label[key][field] for field in fields]
        elif key in anchor_fields:
            anchors = [item.get(field) for item in label[key] for field in anchor_fields[key]]
        else:
            anchors = label[key]  # Certificates and honours are string lists.
        new_text = "".join(lines[:start] + lines[end:])
        normalized_text = compact(new_text)
        # Only identity anchors matter, not shared dates, technologies or prose.
        # No RNG calls here: unaffected candidates keep the original ordering.
        if any(len(anchor) >= 3 and anchor in normalized_text
               for value in anchors if isinstance(value, str)
               for anchor in (compact(value),)):
            continue
        new_label = copy.deepcopy(label)
        if fields is None:
            new_label[key] = []
        else:
            for field in fields:
                new_label[key][field] = None
        yield new_text, new_label


def _layout(text, label, rng):
    lines = text.splitlines(keepends=True)
    sections = _sections(lines)
    original = text
    if rng.random() < 0.7:
        for index, key in sections:
            raw = lines[index]
            heading = raw.strip().rstrip(":").strip()
            en, vi = _TRANSLATE[key]
            translated = en if any(ord(c) > 127 for c in heading) else vi
            if heading.islower():
                translated = translated.lower()
            elif heading.istitle():
                translated = translated.title()
            lines[index] = raw.replace(heading, translated, 1)
    bullets = {match.group(2) for line in lines
               if (match := re.match(r"^([ \t]*)([-•*●])(?=\s)", line))}
    if bullets:
        source = rng.choice(sorted(bullets))
        replacement = rng.choice([c for c in "-•*●" if c != source])
        lines = [re.sub(r"^([ \t]*)" + re.escape(source) + r"(?=\s)",
                        lambda match: match.group(1) + replacement, line) for line in lines]
    candidates = []
    for n in range(len(sections) - 1):
        start, _ = sections[n]
        middle, _ = sections[n + 1]
        end = sections[n + 2][0] if n + 2 < len(sections) else len(lines)
        # A missing final newline would merge two lines after moving a block.
        if lines[middle - 1].endswith(("\n", "\r")) and lines[end - 1].endswith(("\n", "\r")):
            candidates.append((start, middle, end))
    if candidates and (rng.random() < 0.5 or "".join(lines) == original):
        start, middle, end = rng.choice(candidates)
        lines = lines[:start] + lines[middle:end] + lines[start:middle] + lines[end:]
    if "".join(lines) == original and sections:
        index, key = sections[0]
        heading = lines[index].strip().rstrip(":").strip()
        en, vi = _TRANSLATE[key]
        translated = en if any(ord(c) > 127 for c in heading) else vi
        lines[index] = lines[index].replace(heading, translated, 1)
    if "".join(lines) != original:
        yield "".join(lines), copy.deepcopy(label)


def make_variant(text: str, label: dict, rng: random.Random,
                 forbidden: set[str] = frozenset()) -> tuple[str, dict, str] | None:
    """Return a valid randomized variant, or None when no transformation works."""
    if schema_errors(label):
        return None
    original_missing = ungrounded(text, label)
    baseline = len(original_missing)
    kinds = ["swap", "drop", "layout"]
    rng.shuffle(kinds)
    for kind in kinds:
        variants = (_swap(text, label, rng, forbidden) if kind == "swap" else
                    _drop(text, label, rng) if kind == "drop" else _layout(text, label, rng))
        for new_text, new_label in variants:
            missing = ungrounded(new_text, new_label)
            if (new_text != text and not schema_errors(new_label) and len(missing) <= baseline
                    and (kind != "drop" or set(missing) <= set(original_missing))):
                return new_text, new_label, kind
    return None
