"""Nạp CV theo lô: đây là điểm vào của bước 1 cho CV (API `POST /cv` gọi `CvIngestor.ingest_one`).

Với mỗi lô:
    1. `cv_pipeline.build_cv_record` cho từng CV (bước 1-8, không cần GPU / database)
    2. `step09_embed` tính vector cho cả lô một lần (dùng GPU hiệu quả hơn từng CV)
    3. `step10_save` ghi cả lô trong một giao dịch; lỗi thì ghi lại từng CV

Xử lý lỗi:
- sai định dạng -> nhật ký 'invalid' ngay, không tạo CV;
- trùng nội dung -> nhật ký 'duplicate' (kèm cv_id của bản đã có);
- tính vector / ghi lỗi -> thử lại tối đa 3 lần, rồi nhật ký 'failed'; KHÔNG còn dòng nào của CV đó trong database
  (giao dịch đã rollback).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

import psycopg

from cvmatch.shared.ai_models import Encoder
from cvmatch.shared import after_commit_events as events
from cvmatch.stage1_prepare_documents.save_helpers import log_ingest, log_ingest_now, with_retry
from cvmatch.stage1_prepare_documents.cv.step09_embed import embed_records
from cvmatch.stage1_prepare_documents.cv.step10_save import write_cv, write_cvs
from cvmatch.stage1_prepare_documents.cv.step02_duplicate_lookup_db import BatchDedup, PgDedup
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord, DuplicateCV
from cvmatch.stage1_prepare_documents.cv.cv_input_schema import InvalidCV

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


@dataclass
class IngestOutcome:
    source: str                        # tên file / vị trí trong lô
    status: str                        # ok | invalid | duplicate | failed
    cv_id: str | None = None
    version: int | None = None
    flags: list[str] = field(default_factory=list)
    detail: dict = field(default_factory=dict)


class CvIngestor:
    def __init__(self, db_connection: psycopg.Connection, context: CvContext, encoder: Encoder, *, batch_size: int = 32):
        self.db_connection = db_connection
        self.context = context
        self.encoder = encoder
        self.batch_size = batch_size

    def ingest_many(self, items: list[tuple[str, Any]]) -> list[IngestOutcome]:
        """`items`: danh sách (tên nguồn, CV JSON). Trả về kết quả theo đúng thứ tự."""
        outcomes: list[IngestOutcome] = []
        for start in range(0, len(items), self.batch_size):
            outcomes.extend(self._batch(items[start:start + self.batch_size]))
        return outcomes

    def ingest_one(self, raw: Any, source: str = "api") -> IngestOutcome:
        return self.ingest_many([(source, raw)])[0]

    # ----------------------------------------------------------------- nội bộ

    def _batch(self, items: list[tuple[str, Any]]) -> list[IngestOutcome]:
        versions = (self.context.snapshot.ontology_version, self.context.settings.prep.version, self.encoder.key())
        dedup = BatchDedup(PgDedup(self.db_connection, versions))
        self.context.dedup = dedup
        outcomes: list[IngestOutcome | None] = [None] * len(items)
        ready: list[tuple[int, CvRecord, float]] = []

        # 1) bước 1-8 cho từng CV
        for i, (src, raw) in enumerate(items):
            started = time.perf_counter()
            try:
                record = build_cv_record(raw, self.context)
            except InvalidCV as error:
                log_ingest_now(self.db_connection, "cv", None, "invalid", errors=error.errors, detail={"source": src})
                outcomes[i] = IngestOutcome(src, "invalid", detail={"errors": error.errors})
                continue
            except DuplicateCV as error:
                log_ingest_now(self.db_connection, "cv", None, "duplicate",
                               detail={"source": src, "existing_cv_id": error.existing_cv_id})
                outcomes[i] = IngestOutcome(src, "duplicate", cv_id=error.existing_cv_id)
                continue
            dedup.add(record)     # để CV sau trong cùng lô thấy CV này khi chống trùng
            ready.append((i, record, started))

        # 2) bước 9: vector cho cả lô

        if ready:
            try:
                with_retry(lambda: embed_records([r for _, r, _ in ready], self.encoder, settings=self.context.settings,
                                                 matcher=self.context.matcher, context=self.context),
                           attempts=MAX_ATTEMPTS)
            except Exception as error:  # noqa: BLE001 - GPU hết bộ nhớ, model lỗi...
                ready = self._embed_one_by_one(ready, outcomes, items, error)

        # 3) bước 10: ghi cả lô; lô lỗi -> ghi từng CV, CV lỗi không chặn CV khác
        if ready and self._write_batch(ready, outcomes, items):
            return outcomes  # type: ignore[return-value]
        for i, record, started in ready:
            outcomes[i] = self._write(items[i][0], record, started)
        return outcomes  # type: ignore[return-value]

    def _write_batch(self, ready, outcomes, items) -> bool:
        recs = [r for _, r, _ in ready]
        now = time.perf_counter()
        try:
            with_retry(lambda: write_cvs(self.db_connection, recs,
                                         durations=[int((now - started) * 1000) for _, _, started in ready]),
                       attempts=MAX_ATTEMPTS)
        except Exception as error:  # noqa: BLE001
            log.warning("ghi cả lô lỗi (%s: %s), ghi lại từng CV", type(error).__name__, error)
            return False
        for i, record, _ in ready:
            events.emit("cv_committed", events.CvCommitted(record.cv_id, record.replaces_cv_id))
            outcomes[i] = IngestOutcome(items[i][0], "ok", cv_id=record.cv_id, version=record.version,
                                        flags=list(record.flags))
        return True

    def _embed_one_by_one(self, ready, outcomes, items, batch_err):
        log.warning("tính vector cả lô lỗi (%s), thử từng CV", batch_err)
        ok = []
        for i, record, started in ready:
            err = None
            for _ in range(MAX_ATTEMPTS):
                try:
                    embed_records([record], self.encoder, settings=self.context.settings, matcher=self.context.matcher, context=self.context)
                    err = None
                    break
                except Exception as e:  # noqa: BLE001
                    err = e
            if err is None:
                ok.append((i, record, started))
            else:
                outcomes[i] = self._fail(items[i][0], record, "A10", err)
        return ok

    def _write(self, src: str, record: CvRecord, started: float) -> IngestOutcome:
        last: Exception | None = None
        for _ in range(MAX_ATTEMPTS):
            try:
                write_cv(self.db_connection, record, duration_ms=int((time.perf_counter() - started) * 1000))
                events.emit("cv_committed", events.CvCommitted(record.cv_id, record.replaces_cv_id))
                return IngestOutcome(src, "ok", cv_id=record.cv_id, version=record.version, flags=list(record.flags))
            except psycopg.errors.UniqueViolation as e:
                last = e
                break  # thử lại cũng không hết: vd trùng (người, phiên bản) do hai lần nạp song song
            except Exception as e:  # noqa: BLE001
                last = e
        return self._fail(src, record, "A11", last)

    def _fail(self, src: str, record: CvRecord, step: str, err: Exception | None) -> IngestOutcome:
        detail = {"source": src, "step": step, "error": f"{type(err).__name__}: {err}"}
        log_ingest_now(self.db_connection, "cv", record.cv_id, "failed", version=record.version, flags=record.flags,
                       errors=[detail["error"]], detail=detail)
        return IngestOutcome(src, "failed", cv_id=None, detail=detail)


def delete_cv(db_connection: psycopg.Connection, cv_id: str) -> bool:
    """Xoá CV và MỌI bản song song của nó (bản xử lý lại: cùng nội dung + phiên bản, khác bộ phiên bản cấu hình)."""
    row = db_connection.execute("SELECT content_hash, version FROM cv WHERE cv_id = %s", (cv_id,)).fetchone()
    if row is None:
        return False
    siblings = [str(r["cv_id"]) for r in db_connection.execute(
        "SELECT cv_id FROM cv WHERE content_hash = %s AND version = %s AND cv_id <> %s AND status <> 'deleted'",
        (row["content_hash"], row["version"], cv_id))]
    deleted = _delete_one(db_connection, cv_id)
    for sibling in siblings:
        _delete_one(db_connection, sibling)
    return deleted


def _delete_one(db_connection: psycopg.Connection, cv_id: str) -> bool:
    """Xoá theo yêu cầu (quyền riêng tư): đánh dấu deleted; xoá JSON gốc, bản ẩn danh, vector, vector token, các gạch
    đầu dòng, đoạn bằng chứng kỹ năng. Giữ lại các con số không định danh được (để thống kê)."""
    with db_connection.transaction():
        with db_connection.cursor() as cur:
            cur.execute("SELECT status FROM cv WHERE cv_id = %s FOR UPDATE", (cv_id,))
            row = cur.fetchone()
            if row is None or row["status"] == "deleted":     # xoá lần 2 -> API trả 404
                return False
            cur.execute("SELECT text_raw FROM cv_bullet WHERE cv_id = %s", (cv_id,))
            texts = tuple(r["text_raw"] for r in cur.fetchall())
            cur.execute("SELECT text_raw FROM cv_summary_sentence WHERE cv_id = %s", (cv_id,))
            texts += tuple(r["text_raw"] for r in cur.fetchall())
            cur.execute("UPDATE cv SET status = 'deleted', is_latest = false, raw_json = NULL, anon_json = NULL,"
                        " updated_at = now() WHERE cv_id = %s", (cv_id,))
            cur.execute("DELETE FROM cv_bullet WHERE cv_id = %s", (cv_id,))
            cur.execute("DELETE FROM cv_summary_sentence WHERE cv_id = %s", (cv_id,))
            cur.execute("DELETE FROM cv_vector WHERE cv_id = %s", (cv_id,))
            for table in ("cv_span_tokens", "cv_role_fit", "cv_skill_evidence", "cv_text_search"):
                cur.execute(f"DELETE FROM {table} WHERE cv_id = %s", (cv_id,))
            cur.execute("UPDATE cv_skill SET evidence_snippet = NULL WHERE cv_id = %s", (cv_id,))
            cur.execute("UPDATE cv_experience SET title_raw = NULL WHERE cv_id = %s", (cv_id,))
            cur.execute("UPDATE cv_education SET major_raw = NULL, school_tags = NULL, gpa = NULL, gpa_scale = NULL"
                        " WHERE cv_id = %s", (cv_id,))
            cur.execute("DELETE FROM cv_language WHERE cv_id = %s", (cv_id,))
            log_ingest(cur, "cv", cv_id, "deleted")
    events.emit("cv_deleted", events.CvDeleted(cv_id, texts))
    return True
