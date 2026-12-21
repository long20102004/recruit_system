"""Chay lai Luong A / B cho toan kho khi KB / ham chuan hoa / model doi (thiet ke 03 "Khi co thay doi").

`cvmatch reprocess cv --from A5|A8|A10` va `cvmatch reprocess jd`.

| --from | Khi nao                                    | Lam gi                                                      |
| A5     | KB co ban chup moi                         | Dung lai vector tai lieu neu cung mau va encoder |
| A8     | doi ham chuan hoa / mau ghep van ban        | Tinh lai vector tai lieu    |
| A10    | doi model embedding                         | Tinh lai toan bo vector va token                           |

Ban moi ghi SONG SONG (cv_id moi, cung candidate_key / version / content_hash, bo khoa phien ban MOI); ban cu
giu nguyen va van match duoc voi cau hinh cu. Doi `active.yaml` = chuyen CUNG LUC CV lan JD sang phien ban
moi (quy trinh chuyen phien ban day du - danh gia truoc khi chuyen - de T17).
Vector chi dung lai khi CUNG embed_model (khong bao gio so vector cua hai model).

Dau vao la `cv.raw_json` da luu (A1 da adapter + sua ngay): chay lai A1 la idempotent, rieng thong tin
"ngay chi co nam" (`date_year_only`) cua lan nap dau khong con -> `dates_quality` co the thanh `ok`.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import psycopg

from cvmatch.shared import after_commit_events as events
from cvmatch.shared.ai_models import Encoder
from cvmatch.stage1_prepare_documents.cv.step09_embed import embed_records, embed_span_tokens
from cvmatch.stage1_prepare_documents.cv.step10_save import write_cvs
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext

log = logging.getLogger(__name__)
FROM_STEPS = ("A5", "A8", "A10")


@dataclass
class ReprocessReport:
    entity: str
    from_step: str | None
    keys: tuple[str, str, str]
    n_candidates: int = 0
    n_done: int = 0
    n_failed: int = 0
    reused_doc_vectors: int = 0
    embedded_texts: int = 0
    embedded_token_spans: int = 0          # matching v2: ma tran token BERTScore (luon tinh lai)
    errors: list[dict] = field(default_factory=list)
    duration_s: float = 0.0


def reprocess_cvs(db_connection: psycopg.Connection, context: CvContext, encoder: Encoder, *, from_step: str = "A5",
                  batch_size: int = 32, limit: int | None = None) -> ReprocessReport:
    if from_step not in FROM_STEPS:
        raise ValueError(f"--from phai thuoc {FROM_STEPS}")
    keys = (context.snapshot.ontology_version, context.settings.prep.version, encoder.key())
    rep = ReprocessReport("cv", from_step, keys)
    t0 = time.perf_counter()
    # CV dang dung (moi bo khoa cu) chua co ban song song o bo khoa moi
    rows = db_connection.execute(
        "SELECT c.cv_id::text AS cv_id, c.raw_json, c.content_hash, c.candidate_key, c.version, c.embed_model, c.pipeline_version"
        " FROM cv c WHERE c.status = 'active' AND c.is_latest AND c.raw_json IS NOT NULL"
        " AND (c.ontology_version, c.pipeline_version, c.embed_model) <> (%s, %s, %s)"
        " AND NOT EXISTS (SELECT 1 FROM cv n WHERE n.content_hash = c.content_hash AND n.status = 'active'"
        "   AND n.ontology_version = %s AND n.pipeline_version = %s AND n.embed_model = %s)"
        " ORDER BY c.created_at, c.cv_id", (*keys, *keys)).fetchall()
    if limit:
        rows = rows[:limit]
    rep.n_candidates = len(rows)
    saved = context.dedup
    context.dedup = None                                       # khong dedup: day la ban song song co chu dich
    try:
        for s in range(0, len(rows), batch_size):
            _batch(db_connection, context, encoder, rows[s:s + batch_size], from_step, rep)
    finally:
        context.dedup = saved
    rep.duration_s = round(time.perf_counter() - t0, 3)
    return rep


def _batch(db_connection, context: CvContext, encoder: Encoder, rows: list[dict], from_step: str, rep: ReprocessReport) -> None:
    recs, olds = [], []
    for r in rows:
        try:
            record = build_cv_record(r["raw_json"], context)
        except Exception as e:  # noqa: BLE001 - JSON da luu khong qua A1 cua pipeline moi
            rep.n_failed += 1
            rep.errors.append({"cv_id": r["cv_id"], "error": f"{type(e).__name__}: {e}"})
            continue
        record.content_hash = r["content_hash"]               # giu dinh danh noi dung cua lan nap goc
        record.candidate_key = r["candidate_key"]
        record.version = int(r["version"])
        record.replaces_cv_id = None
        record.is_latest = True
        recs.append(record)
        olds.append(r)
    if not recs:
        return
    need_doc = []
    for record, old in zip(recs, olds):
        # Chi dung lai vector tao tu cung mau van ban va cung encoder.
        doc = None
        if from_step == "A5" and old["embed_model"] == encoder.key() and old["pipeline_version"] == context.settings.prep.version:
            doc = db_connection.execute("SELECT dense FROM cv_vector WHERE cv_id = %s", (old["cv_id"],)).fetchone()
        if doc is None:
            need_doc.append(record)
        else:
            record.vectors = {"embed_model": encoder.key(), "doc_dense": doc["dense"].to_numpy()}
            rep.reused_doc_vectors += 1
    from cvmatch.stage1_prepare_documents.cv.step08_annotate_for_matching import role_fallback

    role_fallback([r for r in recs if not any(r is x for x in need_doc)], encoder, context)
    embed_records(need_doc, encoder, settings=context.settings, matcher=context.matcher, context=context)
    embed_span_tokens([r for r in recs if r.span_tokens is None], encoder, context.settings, context.matcher)
    rep.embedded_texts += len(need_doc)
    rep.embedded_token_spans += sum(len(r.span_tokens or []) for r in recs)
    write_cvs(db_connection, recs)
    for r in recs:
        events.emit("cv_committed", events.CvCommitted(r.cv_id, None))
    rep.n_done += len(recs)


def reprocess_jds(db_connection: psycopg.Connection, context, encoder: Encoder, *, limit: int | None = None) -> ReprocessReport:
    """JD: Luong B lai tren raw_json cua ban moi nhat -> version moi o bo khoa moi (ban cu giu de cau hinh cu
    van chon duoc theo bo khoa). Trang thai tin giu nguyen."""
    from cvmatch.stage1_prepare_documents.jd.step08_embed import embed_jd_records
    from cvmatch.stage1_prepare_documents.jd.step09_save import write_jd
    from cvmatch.stage1_prepare_documents.jd.jd_pipeline import PgJdVersions, build_jd_record

    keys = (context.snapshot.ontology_version, context.settings.prep.version, encoder.key())
    rep = ReprocessReport("jd", None, keys)
    t0 = time.perf_counter()
    rows = db_connection.execute(
        "SELECT j.jd_id, j.version, j.status, j.raw_json FROM jd j WHERE j.is_latest"
        " AND (j.ontology_version, j.pipeline_version, j.embed_model) <> (%s, %s, %s) ORDER BY j.jd_id",
        keys).fetchall()
    if limit:
        rows = rows[:limit]
    rep.n_candidates = len(rows)
    for r in rows:
        try:
            record = build_jd_record(r["raw_json"], context, PgJdVersions(db_connection, keys))
            record.status = r["status"]
            embed_jd_records([record], encoder, context.settings, context.matcher)
            write_jd(db_connection, record)
            rep.n_done += 1
            rep.embedded_texts += 1 + len(record.responsibilities)
            events.emit("jd_committed", events.JdCommitted(record.jd_id, record.version))
        except Exception as e:  # noqa: BLE001
            rep.n_failed += 1
            rep.errors.append({"jd_id": r["jd_id"], "error": f"{type(e).__name__}: {e}"})
    rep.duration_s = round(time.perf_counter() - t0, 3)
    return rep
