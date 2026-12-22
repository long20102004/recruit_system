"""Bước 4 của luồng CV: chuẩn hoá chữ.

- `anon_json` được sửa thành: địa điểm -> mã tỉnh / thành, ngày kết thúc của việc đang làm = tháng nạp CV, mọi ô chữ
  qua `normalize` (chữ thường, bỏ ký tự trang trí, gộp khoảng trắng; tên công nghệ như "c++" giữ nguyên).
- `anon_raw`: bản chỉ chuẩn hoá Unicode (giữ dấu, chữ hoa, ký tự gạch đầu dòng), làm văn bản gốc cho bước 7. Không
  ghi database.
- Gắn cờ `no_diacritics` khi CV tiếng Việt gõ không dấu.
- Xếp kinh nghiệm và dự án từ mới tới cũ (`item_order`); vị trí trong thứ tự này là `item_idx` (0 = mới nhất).
"""

from __future__ import annotations

import copy
from typing import Any

from cvmatch.shared.text_tools.vietnamese_diacritics import no_diacritics
from cvmatch.shared.text_tools.normalize import nfc, normalize
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord


def _map_strings(obj: Any, fn) -> Any:
    """Áp hàm `fn` cho mọi chuỗi trong dict / list lồng nhau."""
    if isinstance(obj, str):
        return fn(obj)
    if isinstance(obj, list):
        return [_map_strings(x, fn) for x in obj]
    if isinstance(obj, dict):
        return {k: _map_strings(v, fn) for k, v in obj.items()}
    return obj


def recency_order(items: list[dict], ingest_ym: str) -> list[int]:
    """Vị trí gốc của các mục, xếp từ mới tới cũ theo (ngày kết thúc, ngày bắt đầu). Không có ngày -> xếp cuối.

    Việc đang làm có ngày kết thúc = tháng nạp CV.
    """
    dated, undated = [], []
    for index, item in enumerate(items):
        end = ingest_ym if item.get("is_current") else item.get("end")
        sort_key = (end or item.get("start") or "", item.get("start") or "")
        (dated if sort_key[0] else undated).append((sort_key, index))
    dated.sort(key=lambda pair: (pair[0], -pair[1]), reverse=True)  # bằng ngày: giữ thứ tự gốc
    return [index for _, index in dated] + [index for _, index in undated]


def free_texts(cv: dict) -> list[str]:
    """Các ô chữ tự do (summary, description), dùng để đo tỉ lệ chữ có dấu."""
    texts = []
    if isinstance(cv.get("summary"), str):
        texts.append(cv["summary"])
    for section in ("experiences", "projects"):
        for item in cv.get(section) or []:
            description = item.get("description")
            if isinstance(description, str):
                texts.append(description)
            elif isinstance(description, list):
                texts.extend(x for x in description if isinstance(x, str))
    return texts


def normalize_cv(record: CvRecord, context: CvContext) -> CvRecord:
    anonymous = record.anon_json or {}
    record.anon_raw = _map_strings(copy.deepcopy(anonymous), nfc)

    normalized = _map_strings(copy.deepcopy(anonymous), lambda s: normalize(s, keep_newlines=True))
    location_code = context.locations(anonymous.get("location"))
    if anonymous.get("location") is not None:
        normalized["location"] = location_code or normalize(anonymous["location"])
    for section in ("experiences", "projects"):
        for item in normalized.get(section) or []:
            if item.get("is_current"):
                item["end"] = context.ingest_ym
    record.anon_json = normalized
    record.meta.location = location_code

    record.item_order = {
        "experience": recency_order(normalized.get("experiences") or [], context.ingest_ym),
        "project": recency_order(normalized.get("projects") or [], context.ingest_ym),
    }

    if no_diacritics(free_texts(record.anon_raw), context.settings.prep.no_diacritics.threshold):
        record.add_flag("no_diacritics")
    return record
