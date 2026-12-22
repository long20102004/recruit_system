"""Luong B: JD JSON -> JdRecord (B1-B7, thuan tru phan embedding) va dich vu nap (B8)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import psycopg

from cvmatch.shared.ai_models import Encoder
from cvmatch.shared import after_commit_events as events
from cvmatch.stage1_prepare_documents.save_helpers import log_ingest_now, with_retry
from cvmatch.stage1_prepare_documents.jd.step07_build_criteria import build_jd_criteria
from cvmatch.stage1_prepare_documents.jd.step01_check_and_normalize import check_jd_input, normalize_jd, build_jd_query_text
from cvmatch.stage1_prepare_documents.jd.step04_find_skills import find_jd_skills
from cvmatch.stage1_prepare_documents.jd.step05_read_requirements import read_jd_requirements
from cvmatch.stage1_prepare_documents.jd.step08_embed import embed_jd_records
from cvmatch.stage1_prepare_documents.jd.step06_split_responsibilities import split_jd_responsibilities
from cvmatch.stage1_prepare_documents.jd.step09_save import compute_warnings, write_jd
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext, UnchangedJD
from cvmatch.stage1_prepare_documents.jd.jd_input_schema import InvalidJD


def build_jd_record(raw: Any, context: PrepContext, versions=None) -> JdRecord:
    """B1-B7 (tru vector) + canh bao B8. Dung som: InvalidJD, UnchangedJD."""
    record = check_jd_input(raw, context, versions)
    for step in (normalize_jd, build_jd_query_text, find_jd_skills, read_jd_requirements, split_jd_responsibilities):
        record = step(record, context)
    build_jd_criteria(record, context)
    record.warnings = compute_warnings(record, context)
    return record


class PgJdVersions:
    """`latest` -> (version lon nhat, raw_json cua no neu CUNG bo khoa phien ban, khong thi None): JD giong het
    nhung o bo khoa khac (vd sau khi doi KB) khong bi coi la `unchanged` - phai nap ban moi."""

    def __init__(self, db_connection: psycopg.Connection, keys: tuple[str, str, str] | None = None):
        self.db_connection = db_connection
        self.keys = keys

    def latest(self, jd_id: str) -> tuple[int, dict | None] | None:
        row = self.db_connection.execute("SELECT version, raw_json, ontology_version, pipeline_version, embed_model FROM jd"
                                " WHERE jd_id = %s ORDER BY version DESC LIMIT 1", (jd_id,)).fetchone()
        if row is None:
            return None
        same = self.keys is None or (row["ontology_version"], row["pipeline_version"], row["embed_model"]) == self.keys
        return int(row["version"]), (row["raw_json"] if same else None)


@dataclass
class JdOutcome:
    source: str
    status: str                 # ok | invalid | unchanged | failed
    jd_id: str | None = None
    version: int | None = None
    warnings: list[dict] = field(default_factory=list)
    detail: dict = field(default_factory=dict)


class JdIngestor:
    def __init__(self, db_connection: psycopg.Connection, context: PrepContext, encoder: Encoder):
        self.db_connection, self.context, self.encoder = db_connection, context, encoder

    def ingest_one(self, raw: Any, source: str = "api") -> JdOutcome:
        t0 = time.perf_counter()
        try:
            record = build_jd_record(raw, self.context, PgJdVersions(
                self.db_connection, (self.context.snapshot.ontology_version, self.context.settings.prep.version, self.encoder.key())))
        except InvalidJD as e:
            log_ingest_now(self.db_connection, "jd", e.jd_id, "invalid", errors=e.errors, detail={"source": source})
            return JdOutcome(source, "invalid", jd_id=e.jd_id, detail={"errors": e.errors})
        except UnchangedJD as e:
            return JdOutcome(source, "unchanged", jd_id=e.jd_id, version=e.version)
        try:
            with_retry(lambda: embed_jd_records([record], self.encoder, self.context.settings, self.context.matcher))
            with_retry(lambda: write_jd(self.db_connection, record, duration_ms=int((time.perf_counter() - t0) * 1000)))
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
            log_ingest_now(self.db_connection, "jd", record.jd_id, "failed", version=record.version, errors=[err],
                           detail={"source": source})
            return JdOutcome(source, "failed", jd_id=record.jd_id, detail={"error": err})
        events.emit("jd_committed", events.JdCommitted(record.jd_id, record.version))
        return JdOutcome(source, "ok", jd_id=record.jd_id, version=record.version, warnings=record.warnings)

    def ingest_many(self, items: list[tuple[str, Any]]) -> list[JdOutcome]:
        return [self.ingest_one(raw, src) for src, raw in items]


def set_jd_status(db_connection: psycopg.Connection, jd_id: str, status: str) -> int | None:
    """JD mo / dong / het han: chi cap nhat `status` cua phien ban moi nhat, khong tinh lai vector."""
    if status not in ("open", "draft", "closed", "expired"):
        raise ValueError(f"status khong hop le: {status}")
    with db_connection.transaction():
        # trang thai la cua TIN TUYEN DUNG: ap cho moi ban (ke ca ban song song cua phien ban khac)
        row = db_connection.execute("UPDATE jd SET status = %s, updated_at = now() WHERE jd_id = %s AND is_latest"
                           " RETURNING version", (status, jd_id)).fetchone()
        if row is not None:
            db_connection.execute("UPDATE jd SET status = %s, updated_at = now() WHERE jd_id = %s AND NOT is_latest",
                         (status, jd_id))
    if row is None:
        return None
    events.emit("jd_status_changed", events.JdStatusChanged(jd_id, row["version"], status))
    return row["version"]
