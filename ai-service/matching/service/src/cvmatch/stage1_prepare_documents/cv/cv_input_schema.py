"""Định dạng CV JSON mà module nhận (sau khi đã đổi tên trường ở `step01_unwrap_input.py`).

- Sai kiểu (vd `experiences` không phải danh sách) -> `InvalidCV`, không nạp tiếp.
- Trường tuỳ chọn bị thiếu -> danh sách rỗng / None.
- Trường lạ không có trong định dạng vẫn được GIỮ trong raw_json (extra="allow"); bước ẩn danh sẽ lọc.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class _Base(BaseModel):
    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)


def _none_to_list(value: Any) -> Any:
    return [] if value is None else value


class Experience(_Base):
    title: str | None = None
    company: str | None = None
    start: str | int | None = None
    end: str | int | None = None
    is_current: bool | None = None
    description: list[str] | str | None = None
    technologies: list[str] = Field(default_factory=list)
    kind: str | None = None                # job | intern (nếu module bóc tách CV có ghi)

    _tech = field_validator("technologies", mode="before")(_none_to_list)


class Project(_Base):
    name: str | None = None
    role: str | None = None
    start: str | int | None = None
    end: str | int | None = None
    is_current: bool | None = None
    description: list[str] | str | None = None
    technologies: list[str] = Field(default_factory=list)
    team_size: int | None = None
    kind: str | None = None                # personal | team (nếu module bóc tách CV có ghi)

    _tech = field_validator("technologies", mode="before")(_none_to_list)


class Education(_Base):
    school: str | None = None
    major: str | None = None
    level: str | None = None
    start: str | int | None = None
    end: str | int | None = None
    status: str | None = None              # vd "đang học"


class CvInput(_Base):
    full_name: str | None = None
    email: str | None = None
    phone: str | int | None = None
    location: str | None = None
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experiences: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    certificates: list[str | dict] = Field(default_factory=list)
    languages: list[str | dict] = Field(default_factory=list)

    _lists = field_validator("skills", "experiences", "projects", "education", "certificates",
                             "languages", mode="before")(_none_to_list)


class InvalidCV(Exception):
    """CV sai định dạng: ghi nhật ký 'invalid', không tạo CV."""

    def __init__(self, errors: list[dict]):
        super().__init__(f"CV sai schema: {len(errors)} loi")
        self.errors = errors


def validate_cv(data: Any) -> CvInput:
    if not isinstance(data, dict):
        raise InvalidCV([{"loc": [], "msg": "CV JSON phai la object", "type": "type_error"}])
    try:
        return CvInput.model_validate(data)
    except ValidationError as error:
        raise InvalidCV([{"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
                         for item in error.errors()]) from None
