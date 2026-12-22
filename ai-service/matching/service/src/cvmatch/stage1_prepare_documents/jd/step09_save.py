"""Bước 9 của luồng JD: cảnh báo cho HR (không chặn) và ghi JD vào database trong một giao dịch."""

from __future__ import annotations

import psycopg

from cvmatch.shared.database import insert_rows, transaction
from cvmatch.stage1_prepare_documents.save_helpers import halfvec, jsonb, log_ingest, upsert_unknown_skills
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext


# Gợi ý cho recruiter (backend hiện trên form đăng tin), theo mã cảnh báo cố định
HINTS = {
    "no_required_skill": "Đánh dấu ít nhất 2–3 kỹ năng là bắt buộc để hệ thống lọc đúng ứng viên.",
    "no_responsibility": "Thêm 3–5 dòng trách nhiệm cụ thể (mỗi dòng một việc) để so khớp với kinh nghiệm ứng viên.",
    "short_query": "Mô tả còn ngắn: thêm trách nhiệm và yêu cầu để kết quả gợi ý chính xác hơn.",
    "many_unmapped_skills": "Một số kỹ năng hệ thống chưa nhận ra: kiểm tra chính tả hoặc dùng tên phổ biến (vd \"ReactJS\" → \"React\").",
}


def compute_warnings(record: JdRecord, context: PrepContext) -> list[dict]:
    """Các cảnh báo về chất lượng JD, kèm gợi ý sửa."""
    warnings = _warnings(record, context)
    for warning in warnings:
        warning.setdefault("hint", HINTS.get(warning["code"]))
    return warnings


def _warnings(record: JdRecord, context: PrepContext) -> list[dict]:
    w = []
    if not any(s.required for s in record.skills_found):
        w.append({"code": "no_required_skill",
                  "message": "JD không có kỹ năng bắt buộc nào gắn được mã: góc nhìn kỹ năng sẽ không dùng được"})
    if not any(not r.is_generic for r in record.responsibilities):
        w.append({"code": "no_responsibility",
                  "message": "JD không có trách nhiệm cụ thể (hoặc toàn bộ là chung chung)"})
    n_words = len((record.query_text or "").split())
    if n_words < context.settings.prep.jd.min_query_words:
        w.append({"code": "short_query", "message": f"Văn bản truy vấn chỉ {n_words} từ: chất lượng match thấp"})
    if record.n_skill_items:
        ratio = len(record.unknown_skills) / record.n_skill_items
        if ratio > context.settings.prep.unknown_skill.warn_ratio:
            w.append({"code": "many_unmapped_skills",
                      "message": f"{ratio:.0%} kỹ năng không gắn được mã: KB có thể thiếu kỹ năng của mảng này"})
    return w


def write_jd(db_connection: psycopg.Connection, record: JdRecord, *, duration_ms: int | None = None) -> None:
    vectors = record.vectors
    if vectors is None:
        raise ValueError("JdRecord chưa có vector (chưa qua bước 8)")
    key = (record.jd_id, record.version)
    with transaction(db_connection) as cur:
        # phiên bản cũ của JD không còn là bản mới nhất
        cur.execute("UPDATE jd SET is_latest = false, updated_at = now() WHERE jd_id = %s AND is_latest",
                    (record.jd_id,))
        cur.execute(
            "INSERT INTO jd(jd_id, version, is_latest, status, raw_json, norm_json, query_text, warnings,"
            " ontology_version, pipeline_version, embed_model)"
            " VALUES (%s, %s, true, %s, %s, %s, %s, %s, %s, %s, %s)",
            (*key, record.status, jsonb(record.raw_json), jsonb(record.norm_json), record.query_text,
             jsonb(record.warnings), record.ontology_version, record.pipeline_version, vectors["embed_model"]))
        m = record.meta
        cur.execute(
            "INSERT INTO jd_meta(jd_id, version, location, work_mode, min_years, max_years, level_rank,"
            " role_group, edu_required, school_tags, gpa_min, gpa_min_scale, lang_req)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (*key, m.location, m.work_mode, m.min_years, m.max_years, m.level_rank, m.role_group,
             m.edu_required, m.school_tags, m.gpa_min, m.gpa_min_scale,
             jsonb(m.lang_req) if m.lang_req is not None else None))
        insert_rows(cur, "jd_requirement_item", ("jd_id", "version", "idx", "text", "text_raw", "kind"),
                    [(*key, r.idx, r.text, r.text_raw, r.kind) for r in record.requirement_items])
        insert_rows(cur, "jd_skill",
                    ("jd_id", "version", "skill_id", "required", "w_imp", "group_id", "source", "raw_text"),
                    [(*key, s.skill_id, s.required, s.w_imp, s.group_id, s.source, s.raw_text)
                     for s in record.skills_found])
        insert_rows(cur, "jd_responsibility",
                    ("jd_id", "version", "idx", "text", "text_raw", "context_text", "is_generic"),
                    [(*key, r.idx, r.text, r.text_raw, r.context_text, r.is_generic)
                     for r in record.responsibilities], chunk=200)
        cur.execute("INSERT INTO jd_vector(jd_id, version, dense, embed_model) VALUES (%s, %s, %s, %s)",
                    (*key, halfvec(vectors["dense"]), vectors["embed_model"]))
        _write_matching_tables(cur, record)
        upsert_unknown_skills(cur, record.unknown_skills, "jd")
        log_ingest(cur, "jd", record.jd_id, "ok", version=record.version,
                   flags=[w["code"] for w in record.warnings], duration_ms=duration_ms)


def _write_matching_tables(cur, record: JdRecord) -> None:
    """Các bảng dùng cho tìm ứng viên và chấm điểm: truy vấn, tiêu chí, kỹ năng theo nhóm, vector token."""
    key = (record.jd_id, record.version)
    insert_rows(cur, "jd_query", ("jd_id", "version", "target_groups", "query_text"),
                [(*key, jsonb(record.target_groups), record.query_text_v2)])
    insert_rows(cur, "jd_criterion", ("jd_id", "version", "criterion_id", "type", "required", "critical",
                                     "group_no", "text_raw", "object_concepts", "fields"),
                [(*key, c.criterion_id, c.type, c.required, c.critical, c.group_no,
                  c.text_raw, c.object_concepts, jsonb(c.fields)) for c in record.criteria])
    insert_rows(cur, "jd_skill_requirement", ("concept_id", "jd_id", "version", "group_no", "required"),
                [(s.concept_id, *key, s.group_no, s.required) for s in record.skill_requirements])
    insert_rows(cur, "jd_criterion_tokens", ("jd_id", "version", "criterion_id", "part", "model_rev",
                                            "n_tokens", "tokens_json", "emb"),
                [(*key, t.criterion_id, t.part, record.token_model_rev, t.n_tokens, t.tokens_json,
                  t.emb) for t in record.criterion_tokens], chunk=200)
