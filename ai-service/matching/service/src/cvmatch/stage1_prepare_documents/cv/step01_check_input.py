"""Bước 1 của luồng CV: nhận JSON, đổi tên trường về chuẩn, kiểm kiểu dữ liệu, đưa mọi ngày về "YYYY-MM".

Ví dụ ngày: "03/2022" -> "2022-03", "hiện tại" -> đang làm (is_current = True), "abc" -> None + cờ `date_unparsed`.
"""

from __future__ import annotations

import copy
import uuid
from typing import Any

import re

from cvmatch.shared.text_tools.normalize import is_present, is_year_only, normalize, parse_ym
from cvmatch.stage1_prepare_documents.cv.step01_unwrap_input import adapt_cv
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord
from cvmatch.stage1_prepare_documents.cv.cv_input_schema import validate_cv

DATED_SECTIONS = ("experiences", "projects", "education")      # các mục có ngày bắt đầu / kết thúc
_STUDYING_RE = re.compile(r"đang học|dang hoc|studying|expected")


def fix_dates(cv: dict, flags: list[str], year_only: list[str]) -> None:
    """Sửa ngày về "YYYY-MM" ngay trong dict. Không đọc được -> None + cờ `date_unparsed`.

    "hiện tại" / "present" ở ngày kết thúc -> is_current = True, end = None (học vấn: trạng thái "đang học").
    """
    for section in DATED_SECTIONS:
        for index, item in enumerate(cv.get(section) or []):
            if not isinstance(item, dict):
                continue
            for key in ("start", "end"):
                value = item.get(key)
                if value is None or value == "":
                    item[key] = None
                    continue
                if key == "end" and (is_present(str(value)) or
                                     (section == "education" and _STUDYING_RE.search(normalize(str(value))))):
                    item["end"] = None
                    if section == "education":
                        item.setdefault("status", "đang học")
                    else:
                        item["is_current"] = True
                    continue
                year_month = parse_ym(value, role=key)
                if year_month is None:
                    item[key] = None
                    if "date_unparsed" not in flags:
                        flags.append("date_unparsed")
                else:
                    if is_year_only(value):          # chỉ ghi năm -> ghi lại để đánh giá chất lượng ngày
                        year_only.append(f"{section}[{index}].{key}")
                    item[key] = year_month


def check_cv_input(raw_input: Any, context: CvContext) -> CvRecord:
    """Tạo phiếu CvRecord với cv_id mới, raw_json (đã đổi tên trường + sửa ngày) và các cờ cảnh báo.

    Sai định dạng -> raise InvalidCV (nơi gọi ghi nhật ký, không tạo CV).
    """
    adapted = (adapt_cv(copy.deepcopy(raw_input), null_end_current=context.settings.prep.experience.null_end_current)
               if isinstance(raw_input, dict) else raw_input)
    validated = validate_cv(adapted)

    flags: list[str] = []
    year_only: list[str] = []
    cv = copy.deepcopy(adapted)
    for key in ("skills", "experiences", "projects", "education", "certificates", "languages"):
        if cv.get(key) is None:
            cv[key] = []
    # Chỉ lấy lại giá trị đã ép kiểu, giữ nguyên trường thiếu và null.
    for section in ("experiences", "projects"):
        for item, parsed in zip(cv[section], getattr(validated, section)):
            if "is_current" in item:
                item["is_current"] = parsed.is_current
            if section == "projects" and "team_size" in item:
                item["team_size"] = parsed.team_size
    fix_dates(cv, flags, year_only)

    if not cv["experiences"] and not cv["projects"] and not cv["skills"]:
        flags.append("low_content")      # CV gần như trống

    record = CvRecord(cv_id=str(uuid.uuid4()), ingest_ym=context.ingest_ym, raw_json=cv, flags=flags,
                   date_year_only=year_only)
    record.ontology_version = context.snapshot.ontology_version
    record.pipeline_version = context.settings.prep.version
    return record
