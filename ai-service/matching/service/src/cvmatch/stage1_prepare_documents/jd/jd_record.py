"""`JdRecord`: "phiếu xử lý" của một JD trong bộ nhớ. Các bước 1-8 điền vào phiếu, bước 9 ghi vào database.

Dùng chung ngữ cảnh với luồng CV (`CvContext`: cấu hình, KB, bộ tìm kỹ năng, mẫu chữ, bộ tách từ...), để CV và JD
được chuẩn hoá bằng cùng các hàm và cùng một bản chụp knowledge base.

Phần quan trọng nhất là `criteria`: danh sách TIÊU CHÍ tách từ JD (mỗi trách nhiệm, nhóm kỹ năng, yêu cầu số năm,
bằng cấp, ngoại ngữ... là một tiêu chí). Bước chấm điểm so CV với từng tiêu chí này.
"""

from __future__ import annotations

from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext as PrepContext  # noqa: F401 - dùng chung

# Loại một dòng yêu cầu: số năm, bằng cấp, ngoại ngữ, chỉ nêu kỹ năng, câu chữ khác
RequirementKind = Literal["years", "degree", "language", "skill_only", "text"]
# Loại tiêu chí:
#   responsibility       một câu trách nhiệm ("Xây dựng REST API")
#   title_level          chức danh + cấp bậc
#   skill_group          một nhóm kỹ năng (đạt một trong nhóm là đủ, vd "Java hoặc Kotlin")
#   experience_total     tổng số năm đi làm
#   experience_relevant  số năm làm đúng nghề
#   skill_duration       số năm dùng một kỹ năng ("3 năm Java")
#   context_duration     số năm trong một bối cảnh ("2 năm môi trường production")
#   domain               miền nghiệp vụ (ngân hàng, thương mại điện tử...)
#   education / certification / language   bằng cấp / chứng chỉ / ngoại ngữ
CriterionType = Literal["responsibility", "title_level", "skill_group", "experience_total", "experience_relevant",
                        "skill_duration", "context_duration", "domain", "education", "certification", "language"]


class JdSkill(BaseModel):
    skill_id: str
    required: bool
    w_imp: float
    group_id: int | None = None
    source: Literal["module1", "requirements"]   # từ danh sách kỹ năng gửi kèm, hay đọc ra từ dòng yêu cầu
    raw_text: str | None = None


class JdMeta(BaseModel):
    location: str | None = None
    work_mode: str | None = None
    min_years: float | None = None
    max_years: float | None = None
    level_rank: int | None = None
    role_group: str | None = None
    edu_required: Literal["none", "it_related", "any_degree"] | None = None
    # đọc từ dòng yêu cầu và từ các trường riêng `school_required`, `gpa_min`, `language_required`
    school_tags: list[str] | None = None     # trường / nhóm trường JD ưu tiên (schools.yaml)
    gpa_min: float | None = None             # quy về [0, 1]
    gpa_min_scale: float | None = None
    lang_req: list[dict] | None = None       # [{lang, cefr, text}]


class RequirementItem(BaseModel):
    idx: int
    text: str
    text_raw: str
    kind: RequirementKind


class Responsibility(BaseModel):
    idx: int
    text: str
    text_raw: str
    context_text: str
    is_generic: bool = False


class JdCriterion(BaseModel):
    """Một tiêu chí tách từ JD (bảng `jd_criterion`)."""

    jd_id: str
    version: int
    criterion_id: str
    type: CriterionType
    required: bool                       # bắt buộc (True) hay ưu tiên / lợi thế (False)
    critical: bool = False               # recruiter đánh dấu "không có là loại"
    group_no: int | None = None
    text_raw: str                        # câu gốc trong JD
    object_concepts: list[str] = Field(default_factory=list)   # mã kỹ năng / khái niệm nhắc trong tiêu chí
    fields: dict[str, Any]               # dữ liệu riêng theo loại, vd {"min_months": 36} cho experience_total


class JdSkillRequirement(BaseModel):
    """Một kỹ năng trong một nhóm kỹ năng (bảng `jd_skill_requirement`, dùng cho nhánh tìm theo kỹ năng)."""
    concept_id: str
    group_no: int
    required: bool


class CriterionTokens(BaseModel):
    """Vector token của một tiêu chí, đã nén (bảng `jd_criterion_tokens`)."""
    criterion_id: str
    part: int
    n_tokens: int
    tokens_json: str
    emb: bytes


class JdRecord(BaseModel):
    jd_id: str
    version: int = 1
    status: str = "open"
    raw_json: dict[str, Any]
    norm_json: dict[str, Any] | None = None
    query_text: str | None = None
    skills_found: list[JdSkill] = Field(default_factory=list)
    unknown_skills: list[tuple[str, str | None]] = Field(default_factory=list)
    n_skill_items: int = 0                 # số mục trong danh sách kỹ năng gửi kèm (để tính tỉ lệ kỹ năng lạ)
    meta: JdMeta = Field(default_factory=JdMeta)
    requirement_items: list[RequirementItem] = Field(default_factory=list)
    responsibilities: list[Responsibility] = Field(default_factory=list)
    vectors: dict[str, Any] | None = None
    warnings: list[dict] = Field(default_factory=list)
    ontology_version: str | None = None
    pipeline_version: str | None = None
    criteria: list[JdCriterion] = Field(default_factory=list)
    skill_requirements: list[JdSkillRequirement] = Field(default_factory=list)
    target_groups: list[dict] = Field(default_factory=list)   # nhóm nghề JD tuyển (có thể hơn một nhóm)
    query_text_v2: str | None = None                          # văn bản dùng để tính vector JD (nhánh semantic)
    criterion_tokens: list[CriterionTokens] = Field(default_factory=list)
    token_model_rev: str | None = None


class JdVersionLookup(Protocol):
    def latest(self, jd_id: str) -> tuple[int, dict] | None:
        """-> (version, raw_json) của phiên bản mới nhất, hoặc None."""
        ...


class UnchangedJD(Exception):
    """JD gửi lại giống hệt phiên bản mới nhất -> không tạo phiên bản mới."""

    def __init__(self, jd_id: str, version: int):
        super().__init__(f"JD {jd_id} khong doi (version {version})")
        self.jd_id, self.version = jd_id, version
