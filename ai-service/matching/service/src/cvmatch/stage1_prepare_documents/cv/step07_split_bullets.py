"""Bước 7 của luồng CV: tách mô tả công việc / dự án thành từng gạch đầu dòng (mỗi gạch là một "câu bằng chứng").

- Mô tả là danh sách -> tách thêm khi xuống dòng hoặc trộn câu phủ định và khẳng định.
- Mô tả là đoạn văn -> tách theo xuống dòng, ký tự gạch đầu dòng, rồi dấu chấm câu.
- Bỏ gạch ngắn hơn `bullet.min_words` từ và gạch chỉ chứa ngày tháng.
- Mỗi gạch có: `text_raw` (giữ dấu, chữ hoa), `text` (đã chuẩn hoá), `context_text` = "chức danh: gạch"
  (dự án: "tên dự án: gạch").
- Gắn cờ `has_negation` (câu phủ định), `is_coursework` (bài tập, không phải việc làm thật).

Ví dụ: "- Xây dựng REST API. - Tối ưu truy vấn MySQL; viết unit test" ->
       ["Xây dựng REST API.", "Tối ưu truy vấn MySQL", "viết unit test"]
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from cvmatch.shared.settings import get_settings
from cvmatch.shared.text_tools.normalize import normalize, to_raw
from cvmatch.shared.text_tools.pattern_lists import PatternList, negates_use, read_pattern_file
from cvmatch.stage1_prepare_documents.cv.cv_record import Bullet, CvContext, CvRecord, SummarySentence

# Ký tự gạch đầu dòng
_MARKER = r"[-*+•●○◦▪▫■□◆◇❖★☆✓✔➢➤►▶▸‣∙⁃–—]"
# Gạch đầu dòng ở đầu dòng, hoặc số thứ tự "1." / "2)"
_LEAD_MARKER_RE = re.compile(rf"^\s*(?:{_MARKER}+|\(?\d{{1,2}}[.)](?=\s))\s*")
# Chỗ tách giữa dòng: ký tự gạch đầu dòng, " - " đứng trước chữ, dấu ";"
_INLINE_SPLIT_RE = re.compile(r"\s*[•●▪◦‣∙■□★➢➤►▶✓✔]\s*|\s+[-–—]\s+(?=[^\W\d_])|\s*;\s+")
_HARD_SPLIT_RE = re.compile(r"\s*[•●▪◦‣∙■□★➢➤►▶✓✔]\s*|\s*;\s+")
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
# Viết tắt có dấu chấm nhưng không kết thúc câu: "TP. Hồ Chí Minh", "Q. 1", "e.g. Java", "Mr. A"
_ABBREV_END_RE = re.compile(r"(?:^|[\s(])(?:tp|tx|q|p|tt|st|mr|mrs|ms|dr|e\.g|i\.e|vs|ths|ts|pgs)\.$",
                            re.I)
_WORD_RE = re.compile(r"\w+")
_DATE_WORDS = {"tháng", "thang", "năm", "nam", "to", "đến", "den", "from", "hiện", "tại", "hien",
               "tai", "nay", "present", "now", "t"}


@dataclass(frozen=True)
class BulletPart:
    path: str            # vị trí trong JSON, vd "description[1]" hoặc "description"
    raw: str             # chữ gốc đã chuẩn hoá Unicode, đã bỏ ký tự gạch đầu dòng
    kept: bool           # qua bộ lọc độ dài / ngày tháng
    pos: int | None      # thứ tự trong các gạch ĐƯỢC GIỮ của mục (None nếu bị bỏ)


def strip_marker(text: str) -> str:
    return _LEAD_MARKER_RE.sub("", text, count=1).strip()


def split_sentences(text: str) -> list[str]:
    """Tách câu nhưng không cắt "v.v." / số thập phân / viết tắt: chỉ cắt khi câu sau bắt đầu bằng chữ hoa."""
    pieces = _SENT_SPLIT_RE.split(text)
    sentences: list[str] = []
    for piece in pieces:
        if sentences and piece and (not piece[0].isupper() or _ABBREV_END_RE.search(sentences[-1])):
            sentences[-1] = f"{sentences[-1]} {piece}"     # nối lại vào câu trước
        else:
            sentences.append(piece)
    return sentences


_DASH_RE = re.compile(r"(\s+[-–—]\s+)(?=[^\W\d_])")


def _split_inline(line: str, min_words: int) -> list[str]:
    """Tách giữa dòng. " - " chỉ là dấu tách khi cả hai bên đủ `min_words` từ, nếu không là dấu nối trong một câu:
    "core, Entity framework - Angular 2+, Angularjs." để nguyên, tách ra thì mẩu ngắn bị bỏ và mất kỹ năng."""
    if not min_words:
        return _INLINE_SPLIT_RE.split(line)
    pieces = []
    for chunk in _HARD_SPLIT_RE.split(line):
        head, *rest = _DASH_RE.split(chunk)
        for dash, piece in zip(rest[::2], rest[1::2]):
            if n_words(head) >= min_words and n_words(piece) >= min_words:
                pieces.append(head)
                head = piece
            else:
                head += dash + piece
        pieces.append(head)
    return pieces


def split_text(text: str, *, sentences: bool, min_words: int = 0) -> list[str]:
    """`min_words` khác 0: không tách ở " - " khi một bên quá ngắn (xem `_split_inline`)."""
    parts: list[str] = []
    for line in text.replace("\r", "\n").split("\n"):
        line = strip_marker(line)
        if not line:
            continue
        for chunk in _split_inline(line, min_words):
            chunk = strip_marker(chunk)
            if not chunk:
                continue
            parts.extend(split_sentences(chunk) if sentences else [chunk])
    return [p.strip() for p in parts if p.strip()]


def is_date_only(text: str) -> bool:
    """Gạch chỉ có ngày tháng ("Tháng 3/2022 - nay")."""
    words = [w for w in _WORD_RE.findall(text.lower()) if not w.isdigit() and w not in _DATE_WORDS]
    return not words


def n_words(text: str) -> int:
    return len(_WORD_RE.findall(text))


@lru_cache(maxsize=1)
def _negation() -> PatternList:
    return PatternList(read_pattern_file(get_settings().pattern_path("negation")))


def split_description(description, min_words: int) -> list[BulletPart]:
    """Mô tả của MỘT mục -> các phần theo thứ tự; đánh dấu phần được giữ và thứ tự `pos` của nó."""
    raw_parts: list[tuple[str, str]] = []
    if isinstance(description, list):
        for index, element in enumerate(description):
            if isinstance(element, str):
                raw_parts.extend((f"description[{index}]", p) for p in split_text(element, sentences=False, min_words=min_words))
    elif isinstance(description, str):
        raw_parts.extend(("description", p) for p in split_text(description, sentences=True, min_words=min_words))

    parts: list[BulletPart] = []
    position = 0
    for path, piece in raw_parts:
        sentences = split_sentences(piece) if isinstance(description, list) else [piece]
        mixed = len(sentences) > 1 and len({negates_use(s, _negation()) for s in sentences}) > 1
        # Giữ cả câu ngắn khi tách để không mất bằng chứng.
        for sentence in sentences if mixed else [piece]:
            raw = to_raw(sentence, keep_newlines=False)
            kept = bool(raw) and (mixed or n_words(raw) >= min_words) and not is_date_only(raw)
            parts.append(BulletPart(path, raw, kept, position if kept else None))
            if kept:
                position += 1
    return parts


def item_context(section: str, item_norm: dict) -> str | None:
    """Ngữ cảnh gắn trước gạch: chức danh (kinh nghiệm) hoặc tên dự án (dự án)."""
    if section == "experience":
        return item_norm.get("title") or None
    return item_norm.get("name") or item_norm.get("role") or None


SECTIONS = (("experience", "experiences"), ("project", "projects"))


def split_cv_bullets(record: CvRecord, context: CvContext) -> CvRecord:
    min_words = context.settings.prep.bullet.min_words
    bullets: list[Bullet] = []
    for section, key in SECTIONS:
        raw_items = (record.anon_raw or {}).get(key) or []
        norm_items = (record.anon_json or {}).get(key) or []
        for item_idx, src in enumerate(record.item_order.get(section, [])):
            context_label = item_context(section, norm_items[src])
            for part in split_description(raw_items[src].get("description"), min_words):
                if not part.kept:
                    continue
                text = normalize(part.raw)
                bullets.append(Bullet(
                    section=section,
                    item_idx=item_idx,
                    pos=part.pos,
                    text=text,
                    text_raw=part.raw,
                    context_text=f"{context_label}: {text}" if context_label else text,
                    has_negation=context.patterns.has_negation(text),
                    is_coursework=context.patterns.is_coursework(text),
                ))
    record.bullets = bullets
    record.meta.n_bullets = len(bullets)
    # Các câu trong phần giới thiệu bản thân: "hiểu biết về X" hay nằm ở đây, dùng khi so yêu cầu kiến thức của JD
    summary = (record.anon_raw or {}).get("summary")
    sentences = [p for p in split_description(summary if isinstance(summary, str) else None, min_words) if p.kept]
    record.summary_sentences = []
    for index, part in enumerate(sentences):
        text = normalize(part.raw)
        record.summary_sentences.append(SummarySentence(idx=index, text=text, text_raw=part.raw,
                                                     has_negation=context.patterns.has_negation(text),
                                                     is_coursework=context.patterns.is_coursework(text)))
    return record
