"""Bước 2 của luồng CV: chống trùng và nhận ra phiên bản mới của cùng một người.

- `content_hash` = mã băm SHA-256 của CV ĐẦU VÀO (JSON đã sắp khoá, bỏ khoảng trắng thừa). Hai CV giống hệt nhau có
  cùng mã -> CV sau bị coi là trùng, dừng xử lý.
- `candidate_key` = HMAC-SHA256(khoá bí mật, email đã chuẩn hoá); không có email thì dùng số điện thoại.
  Cùng người gửi CV mới -> cùng mã -> CV mới thành phiên bản tiếp theo, bản cũ không còn là "mới nhất".
  Dùng HMAC (băm có khoá bí mật) thay vì băm thường để không ai dò ngược ra email bằng cách băm thử danh sách email.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from typing import Any

from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord, DuplicateCV


def canonical_json(obj: Any) -> str:
    """JSON dạng chuẩn (khoá sắp xếp, không khoảng trắng) để cùng nội dung luôn ra cùng chuỗi."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def content_hash(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def normalize_email(email: str | None) -> str | None:
    if not email:
        return None
    cleaned = re.sub(r"\s+", "", str(email)).lower()
    return cleaned if "@" in cleaned else None


def normalize_phone(phone: str | int | None) -> str | None:
    """"+84 912 345 678" -> "0912345678"; quá ngắn -> None."""
    if phone is None:
        return None
    digits = re.sub(r"\D", "", str(phone))
    if digits.startswith("84") and len(digits) >= 11:
        digits = "0" + digits[2:]
    return digits if len(digits) >= 9 else None


def candidate_key(email: str | None, phone: str | int | None, key: bytes) -> str | None:
    """Mã người: HMAC của email (ưu tiên) hoặc số điện thoại. Không có cả hai -> None."""
    identity = normalize_email(email)
    kind = "email"
    if identity is None:
        identity, kind = normalize_phone(phone), "phone"
    if identity is None:
        return None
    mac = hmac.new(key, f"{kind}:{identity}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"hmac:{mac}"


def find_duplicate_cv(record: CvRecord, raw_input: Any, context: CvContext) -> CvRecord:
    record.content_hash = content_hash(raw_input)
    record.candidate_key = candidate_key(record.raw_json.get("email"), record.raw_json.get("phone"), context.hmac_key)
    if record.candidate_key is None:
        record.add_flag("no_identity")

    if context.dedup is not None:
        existing = context.dedup.find_by_hash(record.content_hash)
        if existing is not None:
            raise DuplicateCV(existing, record.content_hash)
        if record.candidate_key is not None:
            previous = context.dedup.latest_version(record.candidate_key)
            if previous is not None:     # cùng người đã có CV -> đây là phiên bản tiếp theo
                record.replaces_cv_id, previous_version = previous
                record.version = previous_version + 1
    record.is_latest = True
    return record
