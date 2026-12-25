"""Bước 1-3 của luồng JD.

    check_jd_input       kiểm định dạng, gán số phiên bản (JD gửi lại giống hệt -> dừng, không tạo phiên bản mới)
    normalize_jd         chuẩn hoá chữ bằng CÙNG hàm với CV
    build_jd_query_text  ghép các phần dùng để tìm ứng viên thành một văn bản truy vấn

Văn bản truy vấn ví dụ:
    Chức danh: backend developer
    Kỹ năng: java, spring boot
    Yêu cầu: 2 năm kinh nghiệm java
    Trách nhiệm: xây dựng rest api
"""

from __future__ import annotations

import copy
from typing import Any

from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage1_prepare_documents.cv.step04_normalize import map_strings
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, JdVersionLookup, PrepContext, UnchangedJD
from cvmatch.stage1_prepare_documents.jd.jd_input_schema import as_list, adapt_jd, validate_jd

_STATUSES = {"open", "draft", "closed", "expired"}
_STATUS_ALIASES = {"active": "open", "published": "open", "mở": "open", "đang tuyển": "open",
                   "đóng": "closed", "inactive": "closed", "hết hạn": "expired"}
QUERY_LABELS = ("Chức danh", "Kỹ năng", "Yêu cầu", "Trách nhiệm")


def skill_name(skill: Any) -> str:
    """Kỹ năng có thể gửi dạng chuỗi "Java" hoặc dict {"name": "Java", ...}."""
    return skill.get("name", "") if isinstance(skill, dict) else str(skill)


def check_jd_input(raw: Any, context: PrepContext, versions: JdVersionLookup | None) -> JdRecord:
    adapted = adapt_jd(copy.deepcopy(raw))
    jd_in = validate_jd(adapted)  # InvalidJD
    data = dict(adapted)  # JSON gốc (đã đổi tên trường); chỉ đưa các trường danh sách về dạng mảng
    for key in ("skills", "requirements", "preferred", "responsibilities", "benefits"):
        if key in data:
            data[key] = as_list(data[key])
    jd_id = str(jd_in.jd_id)
    status = normalize(jd_in.status or "open")
    status = _STATUS_ALIASES.get(status, status)
    if status not in _STATUSES:
        status = "open"
    version = 1
    if versions is not None:
        previous = versions.latest(jd_id)
        if previous is not None:
            previous_version, previous_json = previous
            if previous_json == data:
                raise UnchangedJD(jd_id, previous_version)
            version = previous_version + 1
    record = JdRecord(jd_id=jd_id, version=version, status=status, raw_json=data)
    record.ontology_version = context.snapshot.ontology_version
    record.pipeline_version = context.settings.prep.version
    return record


def normalize_jd(record: JdRecord, context: PrepContext) -> JdRecord:
    normalized = map_strings(copy.deepcopy(record.raw_json), normalize)
    if record.raw_json.get("location"):
        normalized["location"] = context.locations(record.raw_json["location"]) or normalized["location"]
    record.norm_json = normalized
    return record


def query_parts(norm: dict) -> dict[str, str]:
    """Nội dung từng dòng của văn bản truy vấn (chưa có nhãn). Giới thiệu công ty, phúc lợi... KHÔNG đưa vào."""
    return {
        "Chức danh": norm.get("title") or "",
        "Kỹ năng": ", ".join(n for n in (skill_name(s) for s in norm.get("skills") or []) if n),
        "Yêu cầu": ". ".join(r for r in norm.get("requirements") or [] if r),
        "Trách nhiệm": ". ".join(r for r in norm.get("responsibilities") or [] if r),
    }


def build_jd_query_text(record: JdRecord, context: PrepContext) -> JdRecord:
    parts = query_parts(record.norm_json or {})
    record.query_text = "\n".join(f"{label}: {parts[label]}" for label in QUERY_LABELS if parts[label])
    return record
