"""Bước 2.1: điều kiện loại cứng, dùng chung cho cả 3 nhánh.

Trả về một đoạn SQL `WITH eligible AS (...)` liệt kê mã các CV / JD được xét. Ba nhánh nối vào bảng `eligible` này.
Nguyên tắc: CHỈ loại khi có dữ liệu chứng minh không đạt. Vd lọc "ít nhất 3 năm": CV thiếu ngày tháng (không tính
được số năm) vẫn được giữ, để bước chấm điểm quyết định.
"""

from uuid import UUID

# Bộ phiên bản: chỉ so CV và JD được xử lý cùng KB, cùng luồng xử lý, cùng model (vector khác model không so được)
VERSION_KEYS = ("ontology_version", "pipeline_version", "embed_model")


def _cv_ids(values):
    ids = []
    for value in values:
        try:
            ids.append(UUID(str(value)))
        except ValueError:
            continue  # mã không đúng dạng UUID thì không thể trùng CV nào trong kho
    return ids


def _scope(conditions, params, key, include, exclude, cast, convert):
    """Thêm điều kiện "chỉ trong danh sách" / "trừ danh sách"."""
    if include is not None:
        conditions.append(f"{key} = ANY(%s::{cast}[])")
        params.append(convert(include))
    if exclude:
        conditions.append(f"{key} <> ALL(%s::{cast}[])")
        params.append(convert(exclude))


def eligible_cv(versions, mode, include, exclude, filters, only_recommendable):
    """Điều kiện chọn CV: đang hoạt động, bản mới nhất, cùng bộ phiên bản, + bộ lọc HR chọn.

    Bộ lọc (`filters`): location (CV không ghi địa điểm vẫn giữ; mặc định nhận cả "remote"), min_years (CV không
    tính được số năm vẫn giữ), language (CV không ghi ngoại ngữ nào vẫn giữ).
    """
    conditions = ["c.status = 'active'", "c.is_latest",
                  "(c.ontology_version, c.pipeline_version, c.embed_model) = (%s, %s, %s)"]
    params = list(versions)
    if mode == "sourcing":
        conditions.append("c.raw_json->'searchable' IS DISTINCT FROM 'false'::jsonb")   # ứng viên ẩn hồ sơ
    if only_recommendable:
        conditions.append("c.recommendable")
    _scope(conditions, params, "c.cv_id", include, exclude, "uuid", _cv_ids)
    if location := filters.get("location"):
        allowed = [location, "remote"] if filters.get("allow_remote", True) else [location]
        conditions.append("(NULLIF(m.location, '') IS NULL OR m.location = ANY(%s::text[]))")
        params.append(allowed)
    if (years := filters.get("min_years")) is not None:
        conditions.append("(m.total_exp_dated IS NOT TRUE OR m.total_exp_months IS NULL"
                          " OR m.total_exp_months >= %s::numeric * 12)")
        params.append(str(years))
    if language := filters.get("language"):
        conditions.append(
            "(NOT EXISTS (SELECT 1 FROM cv_language l WHERE l.cv_id = c.cv_id)"
            " OR EXISTS (SELECT 1 FROM cv_language l WHERE l.cv_id = c.cv_id AND l.lang = %s))"
        )
        params.append(language)
    return (
        "WITH eligible AS (SELECT c.cv_id AS item_id FROM cv c"
        " LEFT JOIN cv_meta m USING (cv_id) WHERE " + " AND ".join(conditions) + ")",
        tuple(params),
    )


def eligible_jd(versions, include, exclude, filters):
    """Điều kiện chọn JD: đang mở, bản mới nhất, cùng bộ phiên bản, chưa hết hạn (`expires_at`), + bộ lọc."""
    conditions = [
        "j.status = 'open'", "j.is_latest",
        "(j.ontology_version, j.pipeline_version, j.embed_model) = (%s, %s, %s)",
        """CASE WHEN j.raw_json->>'expires_at' ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'
                 AND pg_input_is_valid(j.raw_json->>'expires_at', 'timestamp with time zone')
                THEN (j.raw_json->>'expires_at')::timestamptz > CURRENT_TIMESTAMP ELSE true END""",
    ]
    params = list(versions)
    _scope(conditions, params, "j.jd_id", include, exclude, "text", list)
    if location := filters.get("location"):
        conditions.append("(NULLIF(m.location, '') IS NULL OR m.location = %s OR m.work_mode = 'remote')")
        params.append(location)
    if work_mode := filters.get("work_mode"):
        conditions.append("(NULLIF(m.work_mode, '') IS NULL OR m.work_mode = %s)")
        params.append(work_mode)
    return (
        "WITH eligible AS (SELECT j.jd_id AS item_id, j.version FROM jd j"
        " LEFT JOIN jd_meta m USING (jd_id, version) WHERE " + " AND ".join(conditions) + ")",
        tuple(params),
    )
