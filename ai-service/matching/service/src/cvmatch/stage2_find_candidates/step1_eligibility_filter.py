"""Dung CTE dung chung cho ca ba nhanh, chi loai khi co du lieu khong dat."""

from uuid import UUID

VERSION_KEYS = ("ontology_version", "pipeline_version", "embed_model")


def _cv_ids(values):
    ids = []
    for value in values:
        try:
            ids.append(UUID(str(value)))
        except ValueError:
            continue  # ID khong hop le khong the trung voi CV trong kho
    return ids


def _scope(conditions, params, key, include, exclude, cast, convert):
    if include is not None:
        conditions.append(f"{key} = ANY(%s::{cast}[])")
        params.append(convert(include))
    if exclude:
        conditions.append(f"{key} <> ALL(%s::{cast}[])")
        params.append(convert(exclude))


def eligible_cv(versions, mode, include, exclude, filters, only_recommendable):
    conditions = ["c.status = 'active'", "c.is_latest",
                  "(c.ontology_version, c.pipeline_version, c.embed_model) = (%s, %s, %s)"]
    params = list(versions)
    if mode == "sourcing":
        conditions.append("c.raw_json->'searchable' IS DISTINCT FROM 'false'::jsonb")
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
