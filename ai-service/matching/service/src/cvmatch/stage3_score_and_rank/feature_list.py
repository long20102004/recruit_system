"""Danh sách feature (đặc trưng) đưa vào model xếp hạng, theo đúng thứ tự cột của model.

Có hai model LightGBM:
- Model F (12 feature, dùng bình thường): các phép so chữ bằng BERTScore (title_match, responsibility_coverage,
  responsibility_in_role, criteria_coverage, và relevant_experience / months_since_relevant qua mức liên quan của
  từng công việc), độ giống vector cả văn bản (document_similarity), cùng các dữ kiện có cấu trúc (level_fit,
  core_tech_evidence, required_skill_coverage, required_skill_depth, preferred_skill_coverage).
- Model L (8 feature, dự phòng khi BERTScore lỗi / quá thời gian): chỉ dữ kiện có cấu trúc, kinh nghiệm tính theo
  nhóm nghề KB (relevant_experience_kb, months_since_relevant_kb) và document_similarity.
`domain_match` (miền nghiệp vụ) được tính nhưng không vào model, chỉ để giải thích.

Tên feature cũ (trong báo cáo / file CSV cũ) -> tên hiện tại: xem `LEGACY_CODES`.
"""

from typing import Literal

Model = Literal["F", "L"]

FEATURES_F = (
    "title_match",              # độ khớp chức danh
    "responsibility_coverage",  # độ phủ trách nhiệm JD bằng câu kinh nghiệm CV
    "responsibility_in_role",   # như trên, nhân thêm mức liên quan của công việc chứa câu bằng chứng
    "criteria_coverage",        # độ phủ tổng hợp các tiêu chí nội dung
    "document_similarity",      # cosine giữa vector cả CV và vector cả JD
    "relevant_experience",      # thời lượng kinh nghiệm đúng nghề (0..1, đủ 60 tháng là 1)
    "months_since_relevant",    # số tháng từ công việc đúng nghề gần nhất (càng nhỏ càng tốt)
    "level_fit",                # mức phù hợp cấp bậc
    "core_tech_evidence",       # bằng chứng về công nghệ chủ đạo của JD
    "required_skill_coverage",  # độ phủ kỹ năng bắt buộc
    "required_skill_depth",     # thời gian dùng kỹ năng bắt buộc
    "preferred_skill_coverage",  # độ phủ kỹ năng ưu tiên
)
FEATURES_L = (
    "level_fit", "core_tech_evidence", "required_skill_coverage", "required_skill_depth", "preferred_skill_coverage",
    "relevant_experience_kb",    # như relevant_experience, mức liên quan theo nhóm nghề KB
    "months_since_relevant_kb",  # như months_since_relevant, mức liên quan theo nhóm nghề KB
    "document_similarity",
)
EXTRA = ("domain_match",)        # mức khớp miền nghiệp vụ, chỉ để giải thích
ALL_FEATURES = tuple(dict.fromkeys((*FEATURES_F, *FEATURES_L, *EXTRA)))
# feature cần BERTScore (khi BERTScore lỗi thì các feature này thiếu, dùng model L)
BERT_FEATURES = frozenset(("title_match", "responsibility_coverage", "responsibility_in_role", "criteria_coverage",
                           "relevant_experience", "months_since_relevant", "domain_match"))
FEATURES = {"F": FEATURES_F, "L": FEATURES_L}
FEATURE_SCHEMA = {"F": "rerank-12", "L": "rerank-L8"}    # tên bộ feature, ghi trong file model để kiểm khớp
LEGACY_CODES = {
    "D1": "title_match", "B1": "responsibility_coverage", "B_role": "responsibility_in_role",
    "B_all": "criteria_coverage", "E1": "document_similarity", "C2a": "relevant_experience",
    "C4": "months_since_relevant", "D3": "level_fit", "A0": "core_tech_evidence", "A1": "required_skill_coverage",
    "C3a": "required_skill_depth", "A2": "preferred_skill_coverage", "DM": "domain_match",
    "C2d": "relevant_experience_kb", "C4d": "months_since_relevant_kb",
}

# Ràng buộc đơn điệu cho LightGBM: +1 = feature tăng thì điểm không được giảm; -1 = feature tăng thì điểm không được
# tăng. Nhờ vậy model không học điều vô lý kiểu "nhiều kỹ năng bắt buộc hơn lại bị điểm thấp hơn".
_DIRECTIONS = {"months_since_relevant": -1, "months_since_relevant_kb": -1}


def monotone(features) -> tuple[int, ...]:
    return tuple(_DIRECTIONS.get(f, 1) for f in features)


MONOTONE_F = monotone(FEATURES_F)
MONOTONE_L = monotone(FEATURES_L)
MONOTONE = {"F": MONOTONE_F, "L": MONOTONE_L}
