"""Thu tu cot va chieu don dieu cua hai model rerank v2 (rr-4.0, plan F).

Model F (rerank-12): so chu-chu bang BERTScore (title_match, responsibility_coverage, responsibility_in_role,
criteria_coverage; relevant_experience / months_since_relevant qua rel(job)) + cosine tai lieu document_similarity
+ su kien co cau truc (level_fit, core_tech_evidence, required_skill_coverage, required_skill_depth,
preferred_skill_coverage). Model L (rerank-L8, du phong khi BERTScore loi): su kien + relevant_experience_kb /
months_since_relevant_kb (rel theo nhom nghe KB) + document_similarity. `extract` con tinh domain_match (mien nghiep vu,
chi de giai thich).

Ten feature truoc 2026-12-18 (bao cao, CSV feature cu, model card cu) -> ten hien tai: xem `LEGACY_CODES`.
"""

from typing import Literal

Model = Literal["F", "L"]

FEATURES_F = (
    "title_match",              # do khop chuc danh
    "responsibility_coverage",  # do phu trach nhiem
    "responsibility_in_role",   # do phu trach nhiem, can theo vai tro cua cong viec chua bang chung
    "criteria_coverage",        # do phu tong hop cac tieu chi noi dung
    "document_similarity",      # cosine toan van CV - JD
    "relevant_experience",      # thoi luong kinh nghiem dung nghe (0..1, bao hoa 60 thang)
    "months_since_relevant",    # so thang tu cong viec dung nghe gan nhat
    "level_fit",                # muc phu hop cap bac
    "core_tech_evidence",       # bang chung ve cong nghe chu dao
    "required_skill_coverage",  # do phu ky nang bat buoc
    "required_skill_depth",     # thoi luong dung ky nang bat buoc
    "preferred_skill_coverage",  # do phu ky nang uu tien
)
FEATURES_L = (
    "level_fit", "core_tech_evidence", "required_skill_coverage", "required_skill_depth", "preferred_skill_coverage",
    "relevant_experience_kb",    # nhu relevant_experience, rel theo nhom nghe KB
    "months_since_relevant_kb",  # nhu months_since_relevant, rel theo nhom nghe KB
    "document_similarity",
)
EXTRA = ("domain_match",)        # muc khop mien nghiep vu, chi de giai thich
ALL_FEATURES = tuple(dict.fromkeys((*FEATURES_F, *FEATURES_L, *EXTRA)))
BERT_FEATURES = frozenset(("title_match", "responsibility_coverage", "responsibility_in_role", "criteria_coverage",
                           "relevant_experience", "months_since_relevant", "domain_match"))
FEATURES = {"F": FEATURES_F, "L": FEATURES_L}
FEATURE_SCHEMA = {"F": "rerank-12", "L": "rerank-L8"}
LEGACY_CODES = {
    "D1": "title_match", "B1": "responsibility_coverage", "B_role": "responsibility_in_role",
    "B_all": "criteria_coverage", "E1": "document_similarity", "C2a": "relevant_experience",
    "C4": "months_since_relevant", "D3": "level_fit", "A0": "core_tech_evidence", "A1": "required_skill_coverage",
    "C3a": "required_skill_depth", "A2": "preferred_skill_coverage", "DM": "domain_match",
    "C2d": "relevant_experience_kb", "C4d": "months_since_relevant_kb",
}

_DIRECTIONS = {"months_since_relevant": -1, "months_since_relevant_kb": -1}


def monotone(features) -> tuple[int, ...]:
    return tuple(_DIRECTIONS.get(f, 1) for f in features)


MONOTONE_F = monotone(FEATURES_F)
MONOTONE_L = monotone(FEATURES_L)
MONOTONE = {"F": MONOTONE_F, "L": MONOTONE_L}
