"""Chuẩn bị một câu trước khi tính BERTScore. Áp dụng GIỐNG HỆT cho câu JD và câu CV:

1. Dùng văn bản gốc `text_raw` (giữ dấu, giữ chữ hoa / thường), không dùng bản chữ thường.
2. Đổi tên gọi khác của kỹ năng về tên chuẩn theo knowledge base: "K8s" -> "Kubernetes", "ReactJS" -> "React".
   Chỉ đổi khi tên gọi khác thật sự khác tên chuẩn (không đổi "Java" -> "java" chỉ vì KB ghi chữ thường).
3. Che con số: mọi số đứng riêng (kể cả "40%", "3.5") thành "N", để "3 năm" và "5 năm" không làm lệch điểm.
   Số nằm trong tên công nghệ ("K8s", "S3", "ES6") không bị che vì không đứng riêng.

Ví dụ: "Dùng ReactJS 3 năm, giảm 40% lỗi" -> "Dùng React N năm, giảm N lỗi"

Kết quả kèm "bản đồ vị trí" từ câu đã chuẩn bị về câu gốc, để phần giải thích tô màu đúng chữ người dùng đã viết.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.text_tools.normalize import normalize, to_raw

# Số đứng riêng: không dính chữ / dấu chấm phẩy phía trước, không dính chữ phía sau; có thể có phần thập phân và "%".
_STANDALONE_NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*\s?%?(?![\w])")


@dataclass
class PreparedText:
    raw: str                                   # câu gốc (đã chuẩn hoá Unicode)
    text: str                                  # câu đưa vào model
    # Mỗi đoạn: (đầu, cuối trong `text`, đầu, cuối trong `raw`). Đoạn bị thay (tên kỹ năng, số) có độ dài khác nhau.
    segments: list[tuple[int, int, int, int]] = field(default_factory=list)

    def to_raw_span(self, start: int, end: int) -> tuple[int, int]:
        """Đổi đoạn [start, end) của `text` thành đoạn tương ứng trong `raw`.

        Nếu đoạn rơi vào phần bị thay (vd "N" thay cho "40%"), lấy trọn phần gốc bị thay.
        """
        def segment_at(position: int):
            for segment in self.segments:
                if segment[0] <= position < segment[1]:
                    return segment
            return self.segments[-1] if self.segments else (0, 0, 0, 0)

        text_start, text_end, raw_start, raw_end = segment_at(start)
        unchanged = (text_end - text_start) == (raw_end - raw_start) and \
            self.text[text_start:text_end] == self.raw[raw_start:raw_end]
        result_start = raw_start + (start - text_start) if unchanged else raw_start
        text_start, text_end, raw_start, raw_end = segment_at(max(end - 1, start))
        unchanged = (text_end - text_start) == (raw_end - raw_start) and \
            self.text[text_start:text_end] == self.raw[raw_start:raw_end]
        result_end = raw_start + (end - text_start) if unchanged else raw_end
        return result_start, result_end


def _apply_edits(raw: str, edits: list[tuple[int, int, str]]) -> PreparedText:
    """Áp các phép thay (đầu, cuối, chuỗi mới) lên `raw` (không chồng nhau, đã sắp tăng), ghi lại bản đồ vị trí."""
    pieces, segments = [], []
    raw_pos, text_pos = 0, 0
    for raw_start, raw_end, replacement in edits:
        if raw_start > raw_pos:   # đoạn giữ nguyên trước phép thay
            pieces.append(raw[raw_pos:raw_start])
            segments.append((text_pos, text_pos + raw_start - raw_pos, raw_pos, raw_start))
            text_pos += raw_start - raw_pos
        pieces.append(replacement)
        segments.append((text_pos, text_pos + len(replacement), raw_start, raw_end))
        text_pos += len(replacement)
        raw_pos = raw_end
    if raw_pos < len(raw):        # đoạn giữ nguyên ở cuối
        pieces.append(raw[raw_pos:])
        segments.append((text_pos, text_pos + len(raw) - raw_pos, raw_pos, len(raw)))
    return PreparedText(raw=raw, text="".join(pieces), segments=segments)


def prepare_for_bertscore(text_raw: str, matcher: SkillMatcher | None, *, canonicalize_aliases: bool = True,
            mask_numbers: bool = True) -> PreparedText:
    raw = to_raw(text_raw, keep_newlines=False)
    edits: list[tuple[int, int, str]] = []
    if canonicalize_aliases and matcher is not None:
        lower = raw.lower()
        if len(lower) == len(raw):  # lower() giữ nguyên độ dài -> vị trí tìm trên bản chữ thường dùng được cho bản gốc
            for match in matcher.find(lower):
                canonical = matcher.canonical_name(match.skill_id)
                if normalize(canonical) != match.alias:
                    edits.append((match.start, match.end, canonical))
    if mask_numbers:
        replaced = [(start, end) for start, end, _ in edits]
        for match in _STANDALONE_NUMBER.finditer(raw):
            overlaps = any(start < match.end() and match.start() < end for start, end in replaced)
            if not overlaps:
                edits.append((match.start(), match.end(), "N"))
    edits.sort()
    return _apply_edits(raw, edits)
