"""Kiểm tra lời giải thích bằng code trước khi trả về:

1. Mọi câu bằng chứng được trích đều thuộc đúng CV này (không trích nhầm CV khác).
2. Mọi tên công nghệ nhắc trong lời giải thích đều có trong JD hoặc CV (bỏ qua phần trích nguyên văn trong ngoặc kép).
3. Không có từ nhạy cảm / lời khuyên tuyển - loại (danh sách ở config/patterns/explain_forbidden.txt).
4. Có câu "Điểm bị giới hạn" khi CV bị cổng yêu cầu bắt buộc chặn.
5. Ngoài các chỗ code tự điền số liệu, không có chữ số nào (kiểm trên bản render đã che dữ liệu).
Mẫu là cố định nên kiểm không qua nghĩa là có lỗi lập trình -> ném `ExplainCheckError`.
"""

from __future__ import annotations

import re
from pathlib import Path

from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.text_tools.normalize import normalize

CAP_SENTENCE = "Điểm bị giới hạn"
_QUOTED = re.compile(r'"[^"\n]*"')
_DIGIT = re.compile(r"\d")


class ExplainCheckError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def load_forbidden(path: str | Path) -> list[str]:
    """Danh sách từ cấm (chữ thường), bỏ dòng trống và dòng chú thích."""
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line.lower())
    return out


def find_problems(text: str, masked: str, *, cited_evidence: list[str], cv_evidence: set[str],
                  cap_applied: bool, forbidden: list[str], matcher: SkillMatcher | None = None,
                  allowed_skills: set[str] | None = None) -> list[str]:
    """Danh sách lỗi tìm thấy (rỗng = đạt). `text`: bản đầy đủ; `masked`: bản đã che các chỗ code điền."""
    problems = []
    bad = [e for e in cited_evidence if e not in cv_evidence]
    if bad:
        problems.append(f"bang chung khong thuoc CV: {bad}")
    if matcher is not None and allowed_skills is not None:
        unquoted = _QUOTED.sub(" ", text)
        tech = {sid for sid in matcher.find_ids(normalize(unquoted))
                if matcher.snapshot.skills.get(sid) is not None
                and matcher.snapshot.skills[sid].type == "technology"}
        stray = sorted(tech - allowed_skills)
        if stray:
            problems.append(f"cong nghe khong thuoc JD/CV: {stray}")
    low = masked.lower()
    hits = [w for w in forbidden if w in low]
    if hits:
        problems.append(f"tu bi cam: {hits}")
    if cap_applied and CAP_SENTENCE not in text:
        problems.append("thieu cau gioi han diem (cap_applied)")
    digits = _DIGIT.findall(masked)
    if digits:
        problems.append(f"chu so khong do code dien: {len(digits)}")
    return problems
