"""Bước 4: kiểm yêu cầu "có dự án cá nhân / đồ án" bằng chính mục Dự án của CV, không so nghĩa từng câu.

"Có dự án cá nhân hoặc đồ án backend là lợi thế" hỏi một dữ kiện của hồ sơ. BERTScore tìm câu CV giống chữ nên báo không
thấy, dù CV có hẳn mục Dự án. Chỉ dùng cho câu KHÔNG hỏi gì thêm: "Có kinh nghiệm với CRM, ERP (dù là đồ án)" còn hỏi về
CRM / ERP, mục Dự án không trả lời được, nên vẫn hiện câu gần nhất như phần việc khác.

    đạt       : có dự án dùng một kỹ năng nêu trong câu; câu không nêu kỹ năng -> có dự án cùng nghề với tin
    một phần  : có dự án nhưng chưa thấy kỹ năng đó / chưa rõ cùng nghề
    không rõ  : CV không có mục dự án

Chỉ đổi lời giải thích; điểm và feature không đổi.
"""

import re

from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage3_score_and_rank.criteria import CriterionStatus

_PROJECT = re.compile(r"(?:dự án|project)s?\s+(?:cá nhân|môn học|tốt nghiệp|học tập)|đồ án(?:\s+(?:cá nhân|môn học|tốt nghiệp))?"
                      r"|(?:personal|side|academic|capstone|pet|school|university)\s+projects?")
# từ không thêm điều kiện mới cho câu
_FILLER = frozenset("""có đã từng hoặc và là một lợi thế điểm cộng ưu tiên liên quan sử dụng dùng bằng với về trên các những
ít nhất làm qua ứng viên have has having or and is are a an the plus advantage preferred related relevant to with using in
on of at least one any experience""".split())
_MAX_EXTRA_WORDS = 1        # được thừa một từ, thường là tên nghề ("backend", "web")


def asks_only_for_project(text, skill_names=()) -> bool:
    """Câu chỉ hỏi ứng viên có dự án / đồ án hay không. `skill_names`: tên các kỹ năng đã nhận ra trong câu."""
    rest = normalize(text)
    if not _PROJECT.search(rest):
        return False
    rest = _PROJECT.sub(" ", rest)
    for name in sorted((normalize(n) for n in skill_names), key=len, reverse=True):
        rest = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", rest)
    return sum(word not in _FILLER for word in re.findall(r"\w+", rest)) <= _MAX_EXTRA_WORDS


def project_status(criterion, experiences, is_same_role, names) -> CriterionStatus | None:
    """Trạng thái của dòng "có dự án"; None khi câu hỏi thêm điều khác.

    `is_same_role(experience)`: dự án có cùng nghề với tin không. `names`: mã kỹ năng -> tên.
    """
    concepts = set(criterion.object_concepts)
    if criterion.type != "responsibility" or not asks_only_for_project(criterion.text_raw, map(names, concepts)):
        return None
    projects = [e for e in experiences if e.kind.startswith("project")]
    if concepts:
        fits = [e for e in projects
                if concepts & {*e.tech_concepts, *(c for b in e.bullets for c in b.concepts)}]
    else:
        fits = [e for e in projects if is_same_role(e)]
    shown = fits or projects
    status = "met" if fits else "partial" if projects else "unknown"
    evidence = [{"span_id": next(b.span_id for b in e.bullets if b.span_id)}
                for e in shown if any(b.span_id for b in e.bullets)]
    return CriterionStatus(criterion.criterion_id, status,
                           {"check": "project", "n_projects": len(shown),
                            "projects": [e.title_raw for e in shown if e.title_raw]}, evidence)
