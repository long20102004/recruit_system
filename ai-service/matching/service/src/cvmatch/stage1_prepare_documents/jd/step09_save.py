"""B8. Kiem tra (canh bao HR, khong chan) va ghi mot giao dich (thiet ke 05 B8)."""

from __future__ import annotations

import psycopg

from cvmatch.shared.database import insert_rows, transaction
from cvmatch.stage1_prepare_documents.save_helpers import halfvec, jsonb, log_ingest, upsert_unknown_skills
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext


# V-18: goi y cho recruiter (backend hien tren form dang tin), theo `code` on dinh
HINTS = {
    "no_required_skill": "Đánh dấu ít nhất 2–3 kỹ năng là bắt buộc để hệ thống lọc đúng ứng viên.",
    "no_responsibility": "Thêm 3–5 dòng trách nhiệm cụ thể (mỗi dòng một việc) để so khớp với kinh nghiệm ứng viên.",
    "short_query": "Mô tả còn ngắn: thêm trách nhiệm và yêu cầu để kết quả gợi ý chính xác hơn.",
    "many_unmapped_skills": "Một số kỹ năng hệ thống chưa nhận ra: kiểm tra chính tả hoặc dùng tên phổ biến (vd \"ReactJS\" → \"React\").",
}


def compute_warnings(rec: JdRecord, ctx: PrepContext) -> list[dict]:
    w = _warnings(rec, ctx)
    for x in w:
        x.setdefault("hint", HINTS.get(x["code"]))
    return w


def _warnings(rec: JdRecord, ctx: PrepContext) -> list[dict]:
    w = []
    if not any(s.required for s in rec.skills_found):
        w.append({"code": "no_required_skill",
                  "message": "JD không có kỹ năng bắt buộc nào gắn được mã: góc nhìn kỹ năng sẽ không dùng được"})
    if not any(not r.is_generic for r in rec.responsibilities):
        w.append({"code": "no_responsibility",
                  "message": "JD không có trách nhiệm cụ thể (hoặc toàn bộ là chung chung)"})
    n_words = len((rec.query_text or "").split())
    if n_words < ctx.cfg.prep.jd.min_query_words:
        w.append({"code": "short_query", "message": f"Văn bản truy vấn chỉ {n_words} từ: chất lượng match thấp"})
    if rec.n_skill_items:
        ratio = len(rec.unknown_skills) / rec.n_skill_items
        if ratio > ctx.cfg.prep.unknown_skill.warn_ratio:
            w.append({"code": "many_unmapped_skills",
                      "message": f"{ratio:.0%} kỹ năng không gắn được mã: KB có thể thiếu kỹ năng của mảng này"})
    return w


def write_jd(conn: psycopg.Connection, rec: JdRecord, *, duration_ms: int | None = None) -> None:
    v = rec.vectors
    if v is None:
        raise ValueError("JdRecord chua co vector (B7)")
    key = (rec.jd_id, rec.version)
    with transaction(conn) as cur:
        cur.execute("UPDATE jd SET is_latest = false, updated_at = now() WHERE jd_id = %s AND is_latest",
                    (rec.jd_id,))
        cur.execute(
            "INSERT INTO jd(jd_id, version, is_latest, status, raw_json, norm_json, query_text, warnings,"
            " ontology_version, pipeline_version, embed_model)"
            " VALUES (%s, %s, true, %s, %s, %s, %s, %s, %s, %s, %s)",
            (*key, rec.status, jsonb(rec.raw_json), jsonb(rec.norm_json), rec.query_text,
             jsonb(rec.warnings), rec.ontology_version, rec.pipeline_version, v["embed_model"]))
        m = rec.meta
        cur.execute(
            "INSERT INTO jd_meta(jd_id, version, location, work_mode, min_years, max_years, level_rank,"
            " role_group, edu_required, school_tags, gpa_min, gpa_min_scale, lang_req)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (*key, m.location, m.work_mode, m.min_years, m.max_years, m.level_rank, m.role_group,
             m.edu_required, m.school_tags, m.gpa_min, m.gpa_min_scale,
             jsonb(m.lang_req) if m.lang_req is not None else None))
        insert_rows(cur, "jd_requirement_item", ("jd_id", "version", "idx", "text", "text_raw", "kind"),
                    [(*key, r.idx, r.text, r.text_raw, r.kind) for r in rec.requirement_items])
        insert_rows(cur, "jd_skill",
                    ("jd_id", "version", "skill_id", "required", "w_imp", "group_id", "source", "raw_text"),
                    [(*key, s.skill_id, s.required, s.w_imp, s.group_id, s.source, s.raw_text)
                     for s in rec.skills_found])
        insert_rows(cur, "jd_responsibility",
                    ("jd_id", "version", "idx", "text", "text_raw", "context_text", "is_generic"),
                    [(*key, r.idx, r.text, r.text_raw, r.context_text, r.is_generic)
                     for r in rec.responsibilities], chunk=200)
        cur.execute("INSERT INTO jd_vector(jd_id, version, dense, embed_model) VALUES (%s, %s, %s, %s)",
                    (*key, halfvec(v["dense"]), v["embed_model"]))
        _write_v2(cur, rec)
        upsert_unknown_skills(cur, rec.unknown_skills, "jd")
        log_ingest(cur, "jd", rec.jd_id, "ok", version=rec.version,
                   flags=[w["code"] for w in rec.warnings], duration_ms=duration_ms)


def _write_v2(cur, rec: JdRecord) -> None:
    key = (rec.jd_id, rec.version)
    insert_rows(cur, "jd_query", ("jd_id", "version", "target_groups", "query_text"),
                [(*key, jsonb(rec.target_groups), rec.query_text_v2)])
    insert_rows(cur, "jd_criterion", ("jd_id", "version", "criterion_id", "type", "required", "critical",
                                     "group_no", "text_raw", "object_concepts", "fields"),
                [(*key, c.criterion_id, c.type, c.required, c.critical, c.group_no,
                  c.text_raw, c.object_concepts, jsonb(c.fields)) for c in rec.criteria])
    insert_rows(cur, "jd_skill_requirement", ("concept_id", "jd_id", "version", "group_no", "required"),
                [(s.concept_id, *key, s.group_no, s.required) for s in rec.skill_requirements])
    insert_rows(cur, "jd_criterion_tokens", ("jd_id", "version", "criterion_id", "part", "model_rev",
                                            "n_tokens", "tokens_json", "emb"),
                [(*key, t.criterion_id, t.part, rec.token_model_rev, t.n_tokens, t.tokens_json,
                  t.emb) for t in rec.criterion_tokens], chunk=200)
