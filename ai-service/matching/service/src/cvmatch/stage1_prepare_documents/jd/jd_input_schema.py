"""Định dạng JD JSON mà module nhận, và bảng đổi tên trường từ các nguồn khác về tên chuẩn.

Tối thiểu cần: `jd_id`, `title` và ít nhất một trong `skills`, `requirements`, `responsibilities`, `preferred`.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import split_sentences

# --------------------------------------------------------------------------- đổi tên trường

TOP_LEVEL = {
    "id": "jd_id",
    "job_id": "jd_id",
    "job_title": "title",
    "position": "title",
    "company_description": "company_intro",
    "about_company": "company_intro",
    "required_skills": "skills",
    "skill": "skills",
    "requirement": "requirements",
    "qualifications": "requirements",
    "nice_to_have": "preferred",
    "responsibility": "responsibilities",
    "duties": "responsibilities",
    "job_description": "responsibilities",
    "workplace": "location",
    "work_type": "work_mode",
    "years_experience": "min_years",
    "min_experience": "min_years",
    "max_experience": "max_years",
    "seniority": "level",
    "experience_level": "level",
}
SKILL = {"skill": "name", "skill_name": "name", "is_required": "required", "priority": "importance",
         "level": "importance"}


def adapt_jd(raw: Any) -> Any:
    """JSON ngoài -> JSON theo tên trường của module. Không đổi giá trị."""
    if not isinstance(raw, dict):
        return raw
    jd: dict[str, Any] = {}
    for key, value in raw.items():
        new_key = TOP_LEVEL.get(key, key)
        if new_key in jd and jd[new_key] not in (None, "", []):   # không để giá trị rỗng đè lên
            continue
        jd[new_key] = value
    sections = raw.get("sections")
    # JD của bộ dữ liệu tổng hợp: các dòng nằm trong `sections` với khoá r1, r2 (trách nhiệm), m1 (bắt buộc), p1 (ưu tiên)
    if isinstance(sections, dict) and raw.get("id") is not None:
        jd["jd_id"] = raw["id"]
        jd.setdefault("source_id", raw["id"])
        jd.setdefault("title", sections.get("title") or raw.get("scenario_family") or str(raw["id"]))
        if "summary" in sections:
            jd.setdefault("summary", sections["summary"])
        for prefix, field in (("r", "responsibilities"), ("m", "requirements"), ("p", "preferred")):
            lines = [sections[k] for k in sorted(sections) if re.fullmatch(rf"{prefix}\d+", k)]
            if not lines and isinstance(paragraph := sections.get(field), str):
                lines = [s for line in paragraph.splitlines() for s in split_sentences(line) if s.strip()]
            if lines and not jd.get(field):
                jd[field] = lines
    if isinstance(jd.get("skills"), list):
        jd["skills"] = [
            {SKILL.get(k, k): v for k, v in s.items()} if isinstance(s, dict) else s for s in jd["skills"]
        ]
    return jd


# --------------------------------------------------------------------------- schema


class _Base(BaseModel):
    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)


class JdSkillIn(_Base):
    name: str
    required: bool = True
    importance: str | None = None


def as_list(value: Any) -> Any:
    if value is None:
        return []
    if isinstance(value, str):  # đoạn văn -> mỗi dòng một phần tử
        return [line for line in value.splitlines() if line.strip()]
    return value


class JdInput(_Base):
    jd_id: str | int
    title: str
    company_intro: str | None = None
    summary: str | None = None
    location: str | None = None
    work_mode: str | None = None
    min_years: float | None = None
    max_years: float | None = None
    level: str | None = None
    role_group: str | None = None
    edu_required: str | None = None
    # tuỳ chọn; không gửi thì đọc từ `requirements` ("Ưu tiên tốt nghiệp Bách khoa", "GPA >= 3.0", "TOEIC 550")
    school_required: list[str] = Field(default_factory=list)
    gpa_min: float | str | None = None
    language_required: list[str] = Field(default_factory=list)
    skills: list[JdSkillIn | str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    preferred: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    benefits: list[str] = Field(default_factory=list)
    status: str | None = None

    _lists = field_validator("skills", "requirements", "preferred", "responsibilities", "benefits", "school_required",
                             "language_required", mode="before")(as_list)

    @model_validator(mode="after")
    def _enough_to_match(self) -> "JdInput":
        if not (self.skills or self.requirements or self.responsibilities or self.preferred):
            raise ValueError("JD can it nhat mot trong skills, requirements, responsibilities, preferred")
        return self


class InvalidJD(Exception):
    def __init__(self, errors: list[dict], jd_id: str | None = None):
        super().__init__(f"JD sai schema: {len(errors)} loi")
        self.errors = errors
        self.jd_id = jd_id


def validate_jd(data: Any) -> JdInput:
    if not isinstance(data, dict):
        raise InvalidJD([{"loc": [], "msg": "JD JSON phai la object", "type": "type_error"}])
    try:
        return JdInput.model_validate(data)
    except ValidationError as error:
        raise InvalidJD([{"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
                         for item in error.errors()],
                        jd_id=str(data.get("jd_id")) if data.get("jd_id") else None) from None
