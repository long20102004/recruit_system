"""Định dạng request / response của API (pydantic -> tài liệu OpenAPI cho phía Java, xem `/openapi.json`).

Tên lớp và tên trường ở đây là hợp đồng với backend: không đổi tên khi chưa sửa backend (`CvMatchPayloads.java`).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

JdStatus = Literal["open", "draft", "closed", "expired"]
View = Literal["dense", "bm25", "skill", "resp"]


class _Out(BaseModel):
    model_config = ConfigDict(extra="allow")


class CvIngestResult(_Out):
    source: str | None = None
    status: Literal["ok", "duplicate", "invalid", "failed"]
    cv_id: str | None = Field(None, description="ok: cv_id moi; duplicate: cv_id da co")
    version: int | None = None
    flags: list[str] = Field(default_factory=list, description="vd low_content, no_diacritics, date_unparsed")
    detail: dict[str, Any] = Field(default_factory=dict, description="invalid: errors; failed: error")


class CvBatchIn(BaseModel):
    items: list[dict[str, Any]] = Field(..., min_length=1, description="cac CV JSON (dau ra Module 1)")
    background: bool = Field(True, description="true -> tra job_id, xem GET /jobs/{id}")


class CvBatchOut(BaseModel):
    results: list[CvIngestResult]


class CvDeleteOut(BaseModel):
    cv_id: str
    deleted: bool


class JdIngestResult(_Out):
    source: str | None = None
    status: Literal["ok", "unchanged", "invalid", "failed"]
    jd_id: str | None = None
    version: int | None = None
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    detail: dict[str, Any] = Field(default_factory=dict)


class CriterionOut(BaseModel):
    criterion_id: str
    type: str
    required: bool
    critical: bool
    group_no: int | None
    text_raw: str
    object_concepts: list[str]
    fields: dict[str, Any]


class JdCriteriaOut(BaseModel):
    jd_id: str
    jd_version: int
    criteria: list[CriterionOut]


class JdStatusIn(BaseModel):
    status: JdStatus


class JdStatusOut(BaseModel):
    jd_id: str
    version: int
    status: JdStatus


class HardFilters(BaseModel):
    location: str | None = Field(None, description="vd 'TP.HCM'; CV thieu dia diem duoc cho qua")
    min_years: float | None = Field(None, ge=0)
    allow_remote: bool = True


class MatchIn(BaseModel):
    K: int | None = Field(None, ge=1, le=5000, description="so CV Retrieve giu lai (mac dinh retrieve.modes.sourcing.K)")
    N: int | None = Field(None, ge=1, le=500, description="so CV tra ve sau Rerank (mac dinh rerank.N)")
    hard_filters: HardFilters | None = None
    exclude_cv_ids: list[str] = Field(default_factory=list, description="vd CV da phong van")
    include_cv_ids: list[str] | None = Field(
        None, description="chi xet cac CV nay (vd ung vien da nop don); null = ca kho. Pool <= "
                          "retrieve.modes.applicant.bypass_max -> cham va tra TOAN BO pool (bo qua K, N nho hon). "
                          "Nguong mac dinh: 300.")
    views: list[View] | None = Field(None, description="bo qua va tra canh bao views_ignored")
    ref_ym: str | None = Field(None, pattern=r"^\d{4}-\d{2}$", description="thang tham chieu B1 (mac dinh thang nay)")
    only_recommendable: bool = Field(False, description="chi CV cua ung vien dong y nhan goi y (PATCH /cv/{id})")
    min_score: int | None = Field(None, ge=0, le=100, description="chi tra CV co diem >= nguong (goi y tin moi)")
    critical_criteria: list[str] = Field(default_factory=list, description="criterion_id quan trong cho lan match nay")
    background: bool = False


class CvPatchIn(BaseModel):
    recommendable: bool = Field(..., description="ung vien dong y nhan goi y viec lam (ap cho moi ban CV cua ho)")


class CvPatchOut(BaseModel):
    cv_id: str
    recommendable: bool
    cv_ids: list[str] = Field(description="moi ban CV cua ung vien da cap nhat")


class SkillSummary(BaseModel):
    met: list[str] = Field(default_factory=list, description="ky nang JD (bat buoc va uu tien) CV co")
    partial: list[str] = Field(default_factory=list, description="ky nang JD can, CV co ky nang gan (cha/con/anh em)")
    missing: list[str] = Field(default_factory=list, description="ky nang bat buoc chua thay trong CV")


class ItemDetail(BaseModel):
    features: dict[str, float | None] = Field(
        default_factory=dict,
        description="Feature cua rerank-12 va rerank-L8, kem domain_match; null khi thieu du lieu")
    skills: SkillSummary = Field(default_factory=SkillSummary)
    blocked_by: list[str] = Field(default_factory=list, description="chu cua cac yeu cau bat buoc khien ho so bi xep sau")


class MatchItem(ItemDetail):
    cv_id: str
    rank: int
    score: int = Field(..., ge=0, le=100)
    band: Literal["high", "mid", "low"]
    cap_applied: bool
    gated: bool = False
    flags: list[str]


class MatchOut(BaseModel):
    run_id: str = Field(..., description="rerank run - dung cho GET /match/{run_id}/cv/{cv_id}/explain")
    retrieve_run_id: str
    jd_id: str
    jd_version: int
    n_pool: int
    items: list[MatchItem]
    warnings: list[dict[str, Any]]
    timings: dict[str, float]
    degraded: str | None = None


class ReverseFilters(BaseModel):
    location: str | None = Field(None, description="JD khac dia diem (va khong remote) bi loai; JD thieu -> cho qua")
    work_mode: str | None = None


class MatchCvIn(BaseModel):
    K: int | None = Field(None, ge=1, le=500, description="mac dinh retrieve.modes.cv_to_jd.K")
    N: int | None = Field(None, ge=1, le=100, description="mac dinh rerank.reverse_N (10)")
    hard_filters: ReverseFilters | None = None
    exclude_jd_ids: list[str] = Field(default_factory=list)
    include_jd_ids: list[str] | None = Field(None, description="chi xet cac JD nay; null = moi JD dang mo")
    views: list[View] | None = None
    ref_ym: str | None = Field(None, pattern=r"^\d{4}-\d{2}$")
    background: bool = False


class MatchCvItem(ItemDetail):
    jd_id: str
    jd_version: int
    rank: int
    score: int = Field(..., ge=0, le=100)
    band: Literal["high", "mid", "low"]
    cap_applied: bool
    gated: bool = False
    flags: list[str]


class MatchCvOut(BaseModel):
    run_id: str = Field(..., description="rerank run - dung cho GET /match/{run_id}/jd/{jd_id}/explain")
    retrieve_run_id: str
    cv_id: str
    n_pool: int
    items: list[MatchCvItem]
    warnings: list[dict[str, Any]]
    timings: dict[str, float]
    degraded: str | None = None


class PreviewIn(BaseModel):
    cv: dict[str, Any] = Field(..., description="CV JSON tam: KHONG luu lai sau khi tra ket qua")
    N: int | None = Field(None, ge=1, le=100)
    hard_filters: ReverseFilters | None = None
    ref_ym: str | None = Field(None, pattern=r"^\d{4}-\d{2}$")
    n_explain: int | None = Field(None, ge=0, le=100, description="so JD kem giai thich (mac dinh: tat ca)")


class PreviewExplain(BaseModel):
    jd_id: str
    band: str
    band_label: str
    text: str


class PreviewOut(BaseModel):
    status: str
    items: list[MatchCvItem] = Field(default_factory=list)
    explanations: list[PreviewExplain] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    detail: dict[str, Any] = Field(default_factory=dict)
    degraded: str | None = None


class ExplainOut(_Out):
    mode: str
    template_version: str
    cv_id: str
    score: int
    band: str
    band_label: str
    cap_applied: bool
    gated: bool = False
    text: str
    sections: dict[str, Any]
    cache_key: str
    degraded: str | None = None
    criteria: list[dict[str, Any]] = Field(default_factory=list)
    contributions: dict[str, Any] = Field(default_factory=dict)


class JobOut(BaseModel):
    job_id: str
    kind: str
    status: Literal["queued", "running", "done", "failed"]
    created_at: str
    finished_at: str | None = None
    result: Any = None
    error: str | None = None


class TokenStoreStatus(BaseModel):
    status: Literal["ok", "missing_tables", "unavailable"]
    model_rev: str


class HealthOut(_Out):
    status: str = Field(..., description="ok | degraded (DB loi -> HTTP 503)")
    db: str = "ok"
    versions: dict[str, str | None]
    config_files: dict[str, str]
    config_hash: str
    encoder: str
    n_cv: int
    n_jd_open: int = 0
    index_memory_mb: dict[str, float]
    model_rev: str
    token_store: TokenStoreStatus


class ErrorOut(BaseModel):
    detail: str
