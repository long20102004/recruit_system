"""Bước 10 của luồng CV: lưu phiếu CvRecord vào PostgreSQL. Hoặc ghi đủ mọi bảng, hoặc không ghi gì.

`write_cvs` ghi MỘT LÔ CV trong một giao dịch (mỗi bảng một lệnh nhiều dòng), nên không bao giờ có CV "nửa vời".
Nơi gọi thử ghi cả lô trước; lô lỗi -> rollback rồi ghi lại TỪNG CV (`write_cv`) để một CV lỗi không chặn cả lô.
Vì sao gộp lô: mỗi lệnh mang dữ liệu lớn (vector, JSON) bị trễ cố định khoảng 40 ms qua mạng Docker Desktop trên
Windows (đã đo); gộp lại thì chỉ trễ một lần cho cả lô.

Thứ tự trong giao dịch:
 1. `cv` (bản cũ của cùng người -> không còn là bản mới nhất)
 2. `cv_meta`, `cv_experience`, `cv_education`, `cv_language`
 3. `cv_bullet` (lấy mã bullet_id do database cấp)
 4. `cv_skill` (đã có bullet_id để nối bằng chứng)
 5. `cv_vector`, các bảng tính sẵn cho tìm kiếm / chấm điểm, `unknown_skill`, `ingest_log`
Sự kiện `cv_committed` phát SAU khi commit (ở cv_import_service).
"""

from __future__ import annotations

from collections import Counter

import psycopg

from cvmatch.shared.database import transaction
from cvmatch.stage1_prepare_documents.save_helpers import halfvec, insert_rows, jsonb, upsert_unknown_skills
from cvmatch.stage1_prepare_documents.cv.cv_record import CvRecord

_CV_COLS = ("cv_id", "candidate_key", "version", "is_latest", "status", "content_hash", "raw_json",
            "anon_json", "flags", "ontology_version", "pipeline_version", "embed_model")
_META_COLS = ("cv_id", "location", "years_experience", "intern_months", "level_rank", "level_source",
              "role_group", "major_group", "n_bullets", "total_exp_months", "total_exp_dated")
_EXP_COLS = ("idx", "kind", "title_raw", "role_group", "role_group_conf", "role_group_src", "start_ym",
             "end_ym", "is_current", "months", "dates_quality", "env_tags", "domain", "tech_concepts",
             "title_role_groups")
_EDU_COLS = ("idx", "level", "major_raw", "major_group", "status", "end_year", "expected_end_ym",
             "school_tags", "gpa", "gpa_scale")
_LANG_COLS = ("idx", "lang", "test", "score", "cefr", "text")
_BULLET_COLS = ("section", "item_idx", "pos", "text", "text_raw", "context_text", "has_negation",
                "is_coursework", "span_id", "concepts")
_SKILL_COLS = ("cv_id", "skill_id", "ev", "source_field", "evidence_snippet", "bullet_id", "last_used")
_LOG_COLS = ("entity", "entity_id", "version", "status", "flags", "detail", "duration_ms")


def write_cv(db_connection: psycopg.Connection, record: CvRecord, *, duration_ms: int | None = None) -> dict:
    return write_cvs(db_connection, [record], durations=[duration_ms])[record.cv_id]


def write_cvs(db_connection: psycopg.Connection, recs: list[CvRecord],
              durations: list[int | None] | None = None) -> dict[str, dict]:
    """Ghi một lô CV trong MỘT giao dịch. Trả về {cv_id: {(mục, vị trí mục, vị trí gạch): bullet_id}}.

    Lỗi bất kỳ -> rollback cả lô rồi ném lỗi ra ngoài.
    """
    if not recs:
        return {}
    for r in recs:
        if r.vectors is None:
            raise ValueError(f"CvRecord {r.cv_id} chưa có vector (chưa qua bước 9)")
    durations = durations or [None] * len(recs)

    # phiên bản mới nhất của từng người trong lô (hai bản cùng người trong một lô: chỉ bản cao nhất là mới nhất)
    top_version: dict[str, int] = {}
    for r in recs:
        if r.candidate_key:
            top_version[r.candidate_key] = max(r.version, top_version.get(r.candidate_key, 0))

    with transaction(db_connection) as cur:
        # 1) cv
        keys = sorted(top_version)
        if keys:   # "mới nhất" tính riêng trong từng bộ phiên bản: bản xử lý lại theo cấu hình khác giữ nguyên
            r0 = recs[0]
            cur.execute("UPDATE cv SET is_latest = false, updated_at = now()"
                        " WHERE candidate_key = ANY(%s) AND is_latest AND ontology_version = %s"
                        " AND pipeline_version = %s AND embed_model = %s",
                        (keys, r0.ontology_version, r0.pipeline_version, r0.vectors["embed_model"]))
        insert_rows(cur, "cv", _CV_COLS, [
            (r.cv_id, r.candidate_key, r.version,
             (r.candidate_key is None or r.version == top_version[r.candidate_key]), "active",
             r.content_hash, jsonb(r.raw_json), jsonb(r.anon_json), r.flags,
             r.ontology_version, r.pipeline_version, r.vectors["embed_model"])
            for r in recs])
        # bản mới (phiên bản mới / xử lý lại) thừa hưởng cờ "đồng ý nhận gợi ý việc làm" của cùng người
        cur.execute("UPDATE cv n SET recommendable = true WHERE n.cv_id = ANY(%s::uuid[]) AND n.candidate_key IS NOT NULL"
                    " AND EXISTS (SELECT 1 FROM cv o WHERE o.candidate_key = n.candidate_key AND o.recommendable"
                    " AND o.cv_id <> n.cv_id)", ([r.cv_id for r in recs],))

        # 2) thông tin tổng quát, từng mục kinh nghiệm / học vấn / ngoại ngữ
        insert_rows(cur, "cv_meta", _META_COLS, [
            (r.cv_id, r.meta.location, r.meta.years_experience, r.meta.intern_months, r.meta.level_rank,
             r.meta.level_source, r.meta.role_group, r.meta.major_group, r.meta.n_bullets,
             r.meta.total_exp_months, r.meta.total_exp_dated) for r in recs])
        exp_rows, edu_rows = [], []
        for r in recs:
            # idx duy nhất trên cả hai loại mục: kinh nghiệm trước (mới -> cũ), dự án sau
            ordered = sorted(r.experiences, key=lambda e: (e.section != "experience", e.idx))
            for index, experience in enumerate(ordered):
                values = experience.model_dump()
                values["idx"] = index
                exp_rows.append((r.cv_id, *(values[c] for c in _EXP_COLS)))
            edu_rows.extend((r.cv_id, *(e.model_dump()[c] for c in _EDU_COLS)) for e in r.education)
        insert_rows(cur, "cv_experience", ("cv_id", *_EXP_COLS), exp_rows)
        insert_rows(cur, "cv_education", ("cv_id", *_EDU_COLS), edu_rows)
        insert_rows(cur, "cv_language", ("cv_id", *_LANG_COLS),
                    [(r.cv_id, *(getattr(x, c) for c in _LANG_COLS)) for r in recs for x in r.languages])

        # 3) Gạch đầu dòng. RETURNING trả kèm khoá (cv_id, mục, vị trí mục, vị trí gạch), nên việc ghép bullet_id
        #    không phụ thuộc thứ tự các dòng database trả về.
        bullet_ids: dict[str, dict[tuple[str, int, int], int]] = {r.cv_id: {} for r in recs}
        bullet_rows = [(r.cv_id, *(getattr(b, c) for c in _BULLET_COLS)) for r in recs for b in r.bullets]
        if bullet_rows:
            for start in range(0, len(bullet_rows), 500):
                insert_rows(cur, "cv_bullet", ("cv_id", *_BULLET_COLS), bullet_rows[start:start + 500],
                            suffix="RETURNING bullet_id, cv_id, section, item_idx, pos")
                for row in cur.fetchall():
                    bullet_ids[str(row["cv_id"])][(row["section"], row["item_idx"], row["pos"])] = row["bullet_id"]

        insert_rows(cur, "cv_summary_sentence",
                    ("cv_id", "idx", "text", "text_raw", "has_negation", "is_coursework"),
                    [(r.cv_id, s.idx, s.text, s.text_raw, s.has_negation, s.is_coursework)
                     for r in recs for s in r.summary_sentences])

        # 4) kỹ năng
        insert_rows(cur, "cv_skill", _SKILL_COLS, [
            (r.cv_id, s.skill_id, s.ev, s.source_field, s.evidence_snippet,
             bullet_ids[r.cv_id].get(tuple(s.bullet_ref)) if s.bullet_ref else None, s.last_used)
            for r in recs for s in r.skills_found])

        insert_rows(cur, "cv_vector", ("cv_id", "dense", "embed_model"), [
            (r.cv_id, halfvec(r.vectors["doc_dense"]), r.vectors["embed_model"]) for r in recs], chunk=300)

        # 5) bảng tính sẵn cho 3 nhánh tìm kiếm + vector token BERTScore, cùng giao dịch
        _write_matching_tables(cur, recs)

        # 6) kỹ năng lạ chưa có trong KB (đếm gộp cả lô), nhật ký
        counts: Counter[str] = Counter()
        example: dict[str, str | None] = {}
        for r in recs:
            for unknown in r.unknown_skills:
                counts[unknown.text] += 1
                example.setdefault(unknown.text, unknown.example)
        upsert_unknown_skills(cur, [(text, example[text], n) for text, n in sorted(counts.items())], "cv")
        insert_rows(cur, "ingest_log", _LOG_COLS, [
            ("cv", r.cv_id, r.version, "ok", r.flags,
             jsonb({"replaces_cv_id": r.replaces_cv_id, "n_bullets": len(r.bullets),
                    "n_skills": len(r.skills_found)}), d)
            for r, d in zip(recs, durations)])
    return bullet_ids


def _write_matching_tables(cur, recs: list[CvRecord]) -> None:
    """Các bảng tính sẵn ở bước 8 và 9. CV chưa có dữ liệu này -> bỏ qua."""
    recs = [r for r in recs if r.role_fit is not None]
    if not recs:
        return
    insert_rows(cur, "cv_role_fit", ("target_group", "cv_id", "relevant_months", "last_relevant_ym", "has_undated",
                                     "raw_months", "work_months"),
                [(x.target_group, r.cv_id, x.relevant_months, x.last_relevant_ym, x.has_undated, x.raw_months,
                  x.work_months)
                 for r in recs for x in r.role_fit])
    insert_rows(cur, "cv_skill_evidence", ("concept_id", "cv_id", "level", "section", "span_id", "last_ym"),
                [(x.concept_id, r.cv_id, x.level, x.section, x.span_id, x.last_ym)
                 for r in recs for x in r.skill_evidence or []])
    insert_rows(cur, "cv_text_search", ("cv_id", "tsv_work", "tsv_skills"),
                [(r.cv_id, *r.text_search) for r in recs if r.text_search is not None],
                placeholders="(%s, to_tsvector('simple', %s), to_tsvector('simple', %s))")
    insert_rows(cur, "cv_span_tokens", ("cv_id", "span_key", "part", "model_rev", "n_tokens", "tokens_json", "emb"),
                [(r.cv_id, t.span_key, t.part, r.token_model_rev, t.n_tokens, t.tokens_json, t.emb)
                 for r in recs for t in r.span_tokens or []], chunk=100)
