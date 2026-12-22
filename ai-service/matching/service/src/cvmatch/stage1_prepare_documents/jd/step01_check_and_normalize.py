"""B1 kiem schema + cap version, B2 chuan hoa (CUNG ham A4), B3 chon phan de match -> query_text."""

from __future__ import annotations

import copy
from typing import Any

from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage1_prepare_documents.cv.step04_normalize import _map_strings
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, JdVersionLookup, PrepContext, UnchangedJD
from cvmatch.stage1_prepare_documents.jd.jd_input_schema import _as_list, adapt_jd, validate_jd

_STATUSES = {"open", "draft", "closed", "expired"}
_STATUS_ALIASES = {"active": "open", "published": "open", "mở": "open", "đang tuyển": "open",
                   "đóng": "closed", "inactive": "closed", "hết hạn": "expired"}
QUERY_LABELS = ("Chức danh", "Kỹ năng", "Yêu cầu", "Trách nhiệm")


def skill_name(s: Any) -> str:
    return s.get("name", "") if isinstance(s, dict) else str(s)


def check_jd_input(raw: Any, context: PrepContext, versions: JdVersionLookup | None) -> JdRecord:
    adapted = adapt_jd(copy.deepcopy(raw))
    jd_in = validate_jd(adapted)  # InvalidJD
    data = dict(adapted)  # JSON goc (sau adapter); chi dua truong danh sach ve mang
    for key in ("skills", "requirements", "preferred", "responsibilities", "benefits"):
        if key in data:
            data[key] = _as_list(data[key])
    jd_id = str(jd_in.jd_id)
    status = normalize(jd_in.status or "open")
    status = _STATUS_ALIASES.get(status, status)
    if status not in _STATUSES:
        status = "open"
    version = 1
    if versions is not None:
        prev = versions.latest(jd_id)
        if prev is not None:
            if prev[1] == data:
                raise UnchangedJD(jd_id, prev[0])
            version = prev[0] + 1
    record = JdRecord(jd_id=jd_id, version=version, status=status, raw_json=data)
    record.ontology_version = context.snapshot.ontology_version
    record.pipeline_version = context.settings.prep.version
    return record


def normalize_jd(record: JdRecord, context: PrepContext) -> JdRecord:
    norm = _map_strings(copy.deepcopy(record.raw_json), normalize)
    if record.raw_json.get("location"):
        norm["location"] = context.locations(record.raw_json["location"]) or norm["location"]
    record.norm_json = norm
    return record


def query_parts(norm: dict) -> dict[str, str]:
    """Noi dung tung dong cua van ban truy van (khong nhan). company_intro, benefits... KHONG vao."""
    return {
        "Chức danh": norm.get("title") or "",
        "Kỹ năng": ", ".join(n for n in (skill_name(s) for s in norm.get("skills") or []) if n),
        "Yêu cầu": ". ".join(r for r in norm.get("requirements") or [] if r),
        "Trách nhiệm": ". ".join(r for r in norm.get("responsibilities") or [] if r),
    }


def build_jd_query_text(record: JdRecord, context: PrepContext) -> JdRecord:
    parts = query_parts(record.norm_json or {})
    record.query_text = "\n".join(f"{lab}: {parts[lab]}" for lab in QUERY_LABELS if parts[lab])
    return record
