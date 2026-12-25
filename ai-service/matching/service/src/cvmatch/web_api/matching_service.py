"""`MatchingService`: giữ những thứ nạp một lần (cấu hình, knowledge base, model) và cung cấp các thao tác cho API,
demo và công cụ thử. Mỗi hàm mở kết nối database riêng, gọi đúng bước xử lý, ghi log.

Khoá đọc / ghi (`self.lock`): nạp / xoá CV, JD là thao tác GHI (một lúc một thao tác); match và giải thích là ĐỌC
(nhiều request cùng lúc được), nhưng phải chờ thao tác ghi đang chạy xong.
"""

from __future__ import annotations

import logging
import os
from dataclasses import asdict, dataclass
from threading import Thread
from typing import Any
from uuid import uuid4

from cvmatch.web_api.json_logging import Timer, log_event
from cvmatch.web_api.read_write_lock import RWLock
from cvmatch.web_api.warmup import warm_models
from cvmatch.shared.settings import Settings, load_settings
from cvmatch.shared.database import db_url, open_pool
from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
from cvmatch.shared.ai_models import Encoder, FakeEncoder, get_encoder
from cvmatch.shared.bertscore.stored_tokens import token_matrix_version
from cvmatch.stage4_explain.explain import explain_from_run
from cvmatch.stage1_prepare_documents.cv.step01_unwrap_input import unwrap_envelope
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.cv.cv_import_service import CvIngestor, IngestOutcome, delete_cv
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import JdIngestor, JdOutcome, set_jd_status
from cvmatch.stage3_score_and_rank.criteria import blocked_texts, load_criteria
from cvmatch.stage3_score_and_rank import step2_bertscore as bertscore_core
from cvmatch.stage3_score_and_rank.rank_candidates import PairResult, prewarm_tokens, rerank_cv_to_jds, rerank_jd_to_cvs
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES
from cvmatch.stage2_find_candidates.find_candidates import QueryNotFound


def config_and_encoder(config_dir=None, *, fake: bool | None = None, overrides: dict | None = None,
                       ) -> tuple[Settings, Encoder | None]:
    """Cấu hình + encoder phù hợp.

    Encoder giả: tên model đổi thành `fake-...` để vector giả không bao giờ lẫn với vector thật trong cùng database.
    Encoder thật trả None (MatchingService nạp sau, chỉ khi cần).
    """
    if fake is None:
        fake = os.environ.get("CVMATCH_FAKE_ENCODER", "0") == "1"
    extra = dict(overrides or {})
    if not fake:
        return load_settings(config_dir, overrides=extra or None), None
    base = load_settings(config_dir, overrides=extra or None)
    key = base.models.embed.key
    key = key if key.startswith("fake-") else f"fake-{key}"
    extra.setdefault("models", {}).setdefault("embed", {})["key"] = key
    settings = load_settings(config_dir, overrides=extra)
    return settings, FakeEncoder(dim=settings.models.embed.dim, key=key)


@dataclass
class MatchOutcome:
    """Kết quả match đã đóng gói cho API."""

    run_id: str
    retrieve_run_id: str
    jd_id: str
    jd_version: int
    n_pool: int
    items: list[dict]
    warnings: list[dict]
    timings: dict[str, float]
    retrieve_top: list[dict]
    final_items: list[PairResult]
    degraded: str | None


class MatchingService:
    """Dịch vụ dùng chung cho API, demo và công cụ thử (xem đầu file)."""

    def __init__(self, settings: Settings, *, url: str | None = None, encoder: Encoder | None = None,
                 snapshot: KBSnapshot | None = None, hmac_key: str | None = None):
        self.url = url or db_url()
        self.pool = open_pool(self.url)
        self.lock = RWLock()
        with self.connect() as db_connection:
            self.snapshot = snapshot or load_snapshot_db(db_connection, settings.ontology_version)
        self.settings = settings.model_copy(update={"ontology_version": self.snapshot.ontology_version})
        with Timer() as timer:       # nạp model và chạy thử một lần cho "nóng" (request đầu không bị chậm)
            self.encoder = encoder or get_encoder(self.settings, fake=False)
            self.warm_status = warm_models(self.settings, self.encoder)
        self.timings = {"load_encoder_s": timer.s}
        self.context = CvContext.create(self.settings, self.snapshot, hmac_key=hmac_key)
        log_event("services_ready", ontology_version=self.settings.ontology_version, embed_model=self.encoder.key(),
                  **self.timings)

    def connect(self):
        """Muon mot ket noi tu pool; ra khoi `with` thi tra lai, khong dong."""
        return self.pool.connection()

    def __enter__(self) -> "Services":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        self.pool.close()

    def prewarm(self, **ids) -> None:
        """Nap token vao bo nho o luong nen; khong lam gi khi `CVMATCH_TOKEN_CACHE` tat."""
        if bertscore_core.TOKENS.size <= 0:
            return

        def run():
            try:
                with Timer() as t:
                    n = prewarm_tokens(self.url, self.settings, **ids)
                log_event("prewarm_tokens", n=n, duration_s=t.s)
            except Exception:       # chi la tang toc: loi thi request tu doc DB nhu thuong
                logging.getLogger(__name__).warning("prewarm tokens loi", exc_info=True)

        Thread(target=run, name="prewarm-tokens", daemon=True).start()

    def ingest_cvs(self, items: list[tuple[str, Any]], *, batch_size: int = 32) -> list[IngestOutcome]:
        with self.lock.write(), self.connect() as db_connection, Timer() as t:
            out = CvIngestor(db_connection, self.context, self.encoder, batch_size=batch_size).ingest_many(items)
        log_event("ingest_cv", n=len(items), ok=sum(o.status == "ok" for o in out), duration_s=t.s)
        if fresh := [o.cv_id for o in out if o.status == "ok"]:
            self.prewarm(cv_ids=fresh)
        return out

    def ingest_cv(self, raw: Any, source: str = "api") -> IngestOutcome:
        return self.ingest_cvs([(source, raw)])[0]

    def delete_cv(self, cv_id: str) -> bool:
        with self.lock.write(), self.connect() as db_connection:
            ok = delete_cv(db_connection, cv_id)
        bertscore_core.TOKENS.drop(cv_id)
        log_event("delete_cv", cv_id=cv_id, found=ok)
        return ok

    def set_recommendable(self, cv_id: str, value: bool) -> list[str] | None:
        """Bật / tắt nhận gợi ý việc làm cho ỨNG VIÊN của `cv_id` (mọi bản cùng người). None = không có CV."""
        with self.lock.write(), self.connect() as db_connection:
            row = db_connection.execute("SELECT candidate_key FROM cv WHERE cv_id = %s AND status <> 'deleted'",
                               (cv_id,)).fetchone()
            if row is None:
                return None
            ids = [str(r["cv_id"]) for r in db_connection.execute(
                "UPDATE cv SET recommendable = %s, updated_at = now() WHERE cv_id = %s"
                " OR (candidate_key IS NOT NULL AND candidate_key = %s) RETURNING cv_id",
                (value, cv_id, row["candidate_key"]))]
        log_event("set_recommendable", cv_id=cv_id, value=value, n=len(ids))
        return ids

    def ingest_jd(self, raw: Any, source: str = "api") -> JdOutcome:
        with self.lock.write(), self.connect() as db_connection, Timer() as t:
            out = JdIngestor(db_connection, self.context, self.encoder).ingest_one(raw, source)
        log_event("ingest_jd", jd_id=out.jd_id, version=out.version, status=out.status, duration_s=t.s)
        if out.status == "ok":
            self.prewarm(jd_ids=[out.jd_id])
        return out

    def set_jd_status(self, jd_id: str, status: str) -> int | None:
        with self.lock.write(), self.connect() as db_connection:
            return set_jd_status(db_connection, jd_id, status)

    def _norm_filters(self, hf: dict | None) -> dict | None:
        """Bộ lọc địa điểm -> cùng mã chuẩn hoá với dữ liệu CV / JD ("Hà Nội" -> mã tỉnh), để so khớp được."""
        if not hf:
            return None
        hf = dict(hf)
        if hf.get("location"):
            hf["location"] = self.context.locations(hf["location"]) or hf["location"]
        return hf

    def jd_criteria(self, jd_id: str) -> dict:
        with self.connect() as db_connection, db_connection.transaction():
            db_connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            row = db_connection.execute("SELECT version FROM jd WHERE jd_id = %s AND is_latest", (jd_id,)).fetchone()
            if row is None:
                raise QueryNotFound(f"khong co JD {jd_id}")
            version = row["version"]
            return {"jd_id": jd_id, "jd_version": version,
                    "criteria": [asdict(c) for c in load_criteria(db_connection, jd_id, version)]}

    def _outcome(self, out, query_id, *, reverse=False, min_score=None, n_retrieve_top=None, opened=None, preview=False):
        """Kết quả bước 3 -> danh sách item cho API (điểm, nhóm, cờ, feature, kỹ năng đã có / một phần / thiếu)."""
        res = out.retrieval
        warnings = list(res.warnings)
        items, final = [], []
        for p in out.top:
            if opened is not None and p.jd_id not in opened:
                continue
            s = p.scored
            if min_score is not None and s.display_score < min_score:
                continue
            skills = {"met": [], "partial": [], "missing": []}
            for c in out.criteria[p.jd_id]:
                if c.type != "skill_group":
                    continue
                status = p.criteria[c.criterion_id].status
                if status in ("met", "partial"):
                    # kỹ năng ưu tiên mà CV có cũng tính (trang JD tô màu mọi kỹ năng CV có, kể cả ưu tiên)
                    skills[status].append(c.text_raw)
                elif c.required:
                    skills["missing"].append(c.text_raw)
            ids = {"jd_id": p.jd_id, "jd_version": p.jd_version} if reverse else {"cv_id": p.cv_id}
            items.append({**ids, "rank": len(items) + 1 if reverse else s.rank, "score": s.display_score,
                          "band": s.band, "cap_applied": s.cap_applied, "gated": s.gated,
                          "flags": list(s.flags), "features": {k: p.features.values.get(k) for k in ALL_FEATURES},
                          "skills": skills,
                          "blocked_by": blocked_texts(out.criteria[p.jd_id], p.criteria, self.settings.rerank.gate)
                          if s.cap_applied else []})
            final.append(p)
        if opened is not None:
            closed = [p.jd_id for p in out.top if p.jd_id not in opened]
            if closed:
                warnings.append({"code": "jd_closed", "jd_ids": closed})
        timings = {"retrieve_s": out.timings["retrieve"], "rerank_s": out.timings["total"] - out.timings["retrieve"],
                   **{f"rerank.{k}": v for k, v in out.timings.items()}}
        id_key = "jd_id" if reverse else "cv_id"
        top = [{id_key: row["item_id"], **row} for row in res.candidates[:n_retrieve_top]]
        if not preview:
            log_event("match_cv" if reverse else "match", run_id=out.run_id, retrieve_run_id=res.run_id,
                      n_pool=res.n_pool, n=len(items), degraded=out.degraded, **timings)
        return MatchOutcome(out.run_id, res.run_id, query_id, res.query_version, res.n_pool, items,
                            warnings, timings, top, final, out.degraded)

    def match_jd(self, jd_id: str, *, K: int | None = None, N: int | None = None, hard_filters: dict | None = None,
                 exclude_cv_ids: list[str] | None = None, views: list[str] | None = None, reference_month: str | None = None,
                 n_retrieve_top: int = 30, include_cv_ids: list[str] | None = None,
                 only_recommendable: bool = False, min_score: int | None = None,
                 critical_criteria: list[str] | None = None) -> MatchOutcome:
        with self.lock.read(), self.connect() as db_connection:
            out = rerank_jd_to_cvs(db_connection, self.settings, self.snapshot, jd_id, K=K, N=N,
                                   mode="sourcing" if include_cv_ids is None else "applicant",
                                   hard_filters=self._norm_filters(hard_filters), exclude_cv_ids=exclude_cv_ids,
                                   include_cv_ids=include_cv_ids, views=views, reference_month=reference_month, encoder=self.encoder,
                                   only_recommendable=only_recommendable, critical_criteria=critical_criteria or ())
        return self._outcome(out, jd_id, min_score=min_score, n_retrieve_top=n_retrieve_top)

    def match_cv(self, cv_id: str, *, K: int | None = None, N: int | None = None, hard_filters: dict | None = None,
                 exclude_jd_ids: list[str] | None = None, views: list[str] | None = None,
                 reference_month: str | None = None, include_jd_ids: list[str] | None = None) -> MatchOutcome:
        with self.lock.read(), self.connect() as db_connection:
            out = rerank_cv_to_jds(db_connection, self.settings, self.snapshot, cv_id, K=K, N=N,
                                   hard_filters=self._norm_filters(hard_filters), exclude_jd_ids=exclude_jd_ids,
                                   include_jd_ids=include_jd_ids, views=views, reference_month=reference_month, encoder=self.encoder,
                                   require_recommendable=False)
            opened = {r["jd_id"] for r in db_connection.execute(
                "SELECT jd_id FROM jd WHERE jd_id = ANY(%s) AND is_latest AND status = 'open'",
                ([p.jd_id for p in out.top],))}
        return self._outcome(out, cv_id, reverse=True, opened=opened)

    def preview_cv(self, raw: dict, *, N: int | None = None, hard_filters: dict | None = None,
                   reference_month: str | None = None, n_explain: int | None = None) -> dict:
        """Xem trước với CV tạm. Chạy trong một giao dịch luôn rollback, kể cả khi match hoặc giải thích lỗi."""
        tmp = unwrap_envelope(raw)
        if isinstance(tmp, dict):
            # email giả ngẫu nhiên: CV tạm không bao giờ bị coi là phiên bản mới của một ứng viên thật
            tmp = dict(tmp, email=f"preview-{uuid4().hex}@preview.local", phone=None)
        with self.lock.write(), self.connect() as db_connection, db_connection.transaction(force_rollback=True):
            o = CvIngestor(db_connection, self.context, self.encoder).ingest_one(tmp, "preview")
            if o.status not in ("ok", "duplicate"):
                return {"status": o.status, "detail": o.detail}
            out = rerank_cv_to_jds(db_connection, self.settings, self.snapshot, o.cv_id, N=N,
                                   hard_filters=self._norm_filters(hard_filters), reference_month=reference_month, encoder=self.encoder,
                                   require_recommendable=False)
            m = self._outcome(out, o.cv_id, reverse=True, preview=True)
            explanations = []
            for item in m.items[:n_explain]:
                e = explain_from_run(db_connection, m.run_id, item["jd_id"], settings=self.settings, matcher=self.context.matcher)
                explanations.append({k: e[k] for k in ("jd_id", "band", "band_label", "text")})
            return {"status": "ok", "items": m.items, "explanations": explanations,
                    "warnings": m.warnings, "degraded": m.degraded}

    def explain(self, run_id: str, item_id: str, *, force: bool = False, direction: str | None = None) -> dict:
        with self.lock.read(), self.connect() as db_connection, Timer() as timer:
            out = explain_from_run(db_connection, run_id, item_id, settings=self.settings, matcher=self.context.matcher,
                                   force=force, direction=direction)
        log_event("explain", run_id=run_id, item_id=item_id, duration_s=timer.s)
        return out

    def health(self) -> dict:
        """Tình trạng dịch vụ: database, phiên bản, số CV / JD dùng được, bảng vector token."""
        keys = (self.settings.ontology_version, self.settings.prep.version, self.encoder.key())
        n_cv = n_jd_open = 0
        try:
            with self.connect() as db_connection:
                n_cv = db_connection.execute(
                    "SELECT count(*) AS n FROM cv WHERE status = 'active' AND is_latest"
                    " AND (ontology_version, pipeline_version, embed_model) = (%s,%s,%s)", keys).fetchone()["n"]
                n_jd_open = db_connection.execute(
                    "SELECT count(*) AS n FROM jd WHERE status = 'open' AND is_latest"
                    " AND (ontology_version, pipeline_version, embed_model) = (%s,%s,%s)", keys).fetchone()["n"]
                ready = db_connection.execute("SELECT to_regclass('cv_span_tokens') IS NOT NULL"
                                     " AND to_regclass('jd_criterion_tokens') IS NOT NULL AS ready").fetchone()["ready"]
            db, store = "ok", "ok" if ready else "missing_tables"
        except Exception as exc:
            db, store = f"error: {type(exc).__name__}", "unavailable"
        bertscore_settings, rr = self.settings.bertscore, self.settings.rerank
        rev = token_matrix_version(self.encoder, bertscore_settings.layer, rr.bertscore.max_tokens,
                              mask_numbers=bertscore_settings.mask_numbers, canonicalize=bertscore_settings.canonicalize_aliases)
        return {"status": "ok" if db == store == "ok" else "degraded", "db": db,
                "versions": self.settings.versions.model_dump(), "config_files": dict(self.settings.files),
                "config_hash": self.settings.config_hash(), "encoder": self.encoder.key(),
                "n_cv": n_cv, "n_jd_open": n_jd_open, "index_memory_mb": {},
                "warm_cache": self.warm_status, "timings": self.timings,
                "model_rev": rr.ranker.model_rev, "token_store": {"status": store, "model_rev": rev}}
