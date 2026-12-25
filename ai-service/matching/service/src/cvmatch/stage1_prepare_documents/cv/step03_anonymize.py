"""Bước 3 của luồng CV: ẩn danh, để việc chấm điểm không bị ảnh hưởng bởi thông tin cá nhân.

Bỏ khỏi bản dùng để chấm: họ tên, email, số điện thoại, địa chỉ chi tiết, link mạng xã hội, năm sinh, tuổi, giới
tính, ảnh, tình trạng hôn nhân, tên trường. Giữ: tỉnh / thành, ngành, bằng cấp, năm tốt nghiệp, chức danh, mô tả công
việc, kỹ năng.
Trong các ô chữ tự do còn quét thêm: email, số điện thoại, URL, và chính họ tên ứng viên (cả dạng không dấu).
"""

from __future__ import annotations

import copy
import re
from typing import Any

from cvmatch.shared.text_tools.normalize import nfc, strip_diacritics
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord

# Trường thông tin cá nhân ở cấp gốc (tên trường sau khi đã đổi về chuẩn)
PII_TOP_FIELDS = {
    "full_name", "email", "phone", "address", "birth_year", "birth_date", "age", "gender", "sex",
    "photo", "avatar", "image", "marital_status", "nationality", "id_number", "links", "social",
    "socials", "website", "linkedin", "github", "facebook", "references", "referees", "hobbies",
    "interests", "contact", "github_url", "linkedin_url", "portfolio_url", "website_url",
}
PII_EDU_FIELDS = {"school", "gpa"}

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?!\d)")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github|facebook)\.com/\S+", re.I)


def _name_regex(full_name: str | None) -> re.Pattern | None:
    if not full_name or not full_name.strip():
        return None
    name = re.sub(r"\s+", " ", nfc(full_name).strip())
    forms = {name, strip_diacritics(name)}
    parts = name.split(" ")
    if len(parts) >= 2:  # "Nguyễn Văn A" hay được viết đảo "A Nguyễn" / "Van A Nguyen"
        forms |= {f"{parts[-1]} {parts[0]}", strip_diacritics(f"{parts[-1]} {parts[0]}")}
    alts = "|".join(re.escape(f).replace(r"\ ", r"\s+") for f in sorted(forms, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alts})(?!\w)", re.I)


def scrub_text(text: str, name_re: re.Pattern | None) -> str:
    """Xoá email, URL, số điện thoại và họ tên khỏi một đoạn chữ."""
    text = _EMAIL_RE.sub(" ", text)
    text = _URL_RE.sub(" ", text)
    text = _PHONE_RE.sub(" ", text)
    if name_re is not None:
        text = name_re.sub(" ", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def _scrub(obj: Any, name_re: re.Pattern | None) -> Any:
    """Áp `scrub_text` cho mọi chuỗi nằm trong dict / list lồng nhau."""
    if isinstance(obj, str):
        return scrub_text(obj, name_re)
    if isinstance(obj, list):
        return [_scrub(x, name_re) for x in obj]
    if isinstance(obj, dict):
        return {k: _scrub(v, name_re) for k, v in obj.items()}
    return obj


def anonymize(cv: dict) -> dict:
    name_re = _name_regex(cv.get("full_name"))
    anonymous = {k: copy.deepcopy(v) for k, v in cv.items() if k not in PII_TOP_FIELDS}
    anonymous["education"] = [
        {k: v for k, v in item.items() if k not in PII_EDU_FIELDS} if isinstance(item, dict) else item
        for item in anonymous.get("education") or []
    ]
    return _scrub(anonymous, name_re)


def anonymize_cv(record: CvRecord, context: CvContext) -> CvRecord:
    record.anon_json = anonymize(record.raw_json)
    if context.patterns.suspected_injection(" ".join(_iter_strings(record.anon_json))):
        record.add_flag("suspected_injection")  # CV có câu nghi chèn lệnh cho AI: chỉ gắn cờ, vẫn xử lý tiếp
    return record


def _iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for x in obj:
            yield from _iter_strings(x)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_strings(v)
