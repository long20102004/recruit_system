"""Cham, luu, kiem bat bien theo pool va du phong Model L."""

from threading import Event

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.evaluation.export_features import feature_rows
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.cv.cv_import_service import CvIngestor
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import JdIngestor
from cvmatch.stage3_score_and_rank import step2_bertscore as bertscore_core
from cvmatch.stage3_score_and_rank.rank_candidates import rerank_cv_to_jds, rerank_jd_to_cvs

pytestmark = pytest.mark.db


def test_rerank_v2_run(fresh_db_url, kb_mini, monkeypatch):
    migrate(fresh_db_url)
    ranker = {"model_rev": "dev-fixture"}
    settings = load_settings(overrides={"rerank": {"ranker": ranker}, "models": {"embed": {"key": "fake-bge-m3@5617a9f61b"}}})
    context = CvContext.create(settings, kb_mini, hmac_key="test", ingest_ym="2025-10")
    encoder = FakeEncoder(key="fake-bge-m3@5617a9f61b")
    with connect(fresh_db_url) as db:
        cv_ingest = CvIngestor(db, context, encoder)
        ids = []
        for i in range(5):
            cv = {"email": f"v2-{i}@example.com", "skills": ["Docker"], "experiences": [{
                "title": "Backend Developer", "start": "2025-01", "end": f"2025-0{i + 1}",
                "description": ["Built Kafka event streams in production." if i % 2 else
                                "Implemented Docker-based tooling for local development."],
            }]}
            imported = cv_ingest.ingest_one(cv)
            assert imported.status == "ok", imported
            ids.append(str(imported.cv_id))
        jd = JdIngestor(db, context, encoder).ingest_one({
            "jd_id": "m06-backend", "title": "Backend Developer", "skills": ["Docker", "Kafka"],
            "requirements": ["4 months of experience with Kafka"],
            "responsibilities": ["Build Kafka event streams for production systems."],
        })
        assert jd.status == "ok", jd.detail
        db.execute("UPDATE jd_criterion SET critical = true WHERE jd_id = %s AND type = 'skill_duration'", (jd.jd_id,))

        def run(**kwargs):
            return rerank_jd_to_cvs(db, settings, kb_mini, jd.jd_id, reference_month="2025-10", **kwargs)

        full = run(K=5, N=2)
        assert full.model == "F" and full.degraded is None
        assert len(full.results) == 5 and len(full.top) == 2
        assert any(p.scored.gated for p in full.results)
        assert [p.scored.gated for p in full.results] == sorted(p.scored.gated for p in full.results)
        assert all(p.features.values["document_similarity"] is not None for p in full.results)
        assert any(p.features.values["responsibility_coverage"] is not None for p in full.results)
        assert db.execute("SELECT model_rev, degraded FROM rerank_run WHERE run_id = %s", (full.run_id,)).fetchone() == {
            "model_rev": "dev-fixture", "degraded": None,
        }
        for table in ("rerank_result", "rerank_feature"):
            assert db.execute(f"SELECT count(*) AS n FROM {table} WHERE run_id = %s", (full.run_id,)).fetchone()["n"] == 5
        count = db.execute("SELECT count(*) AS n FROM rerank_criterion WHERE run_id = %s", (full.run_id,)).fetchone()["n"]
        assert count == sum(len(p.criteria) for p in full.results)
        saved = db.execute("SELECT band, gated, model, cap_applied FROM rerank_result WHERE run_id = %s ORDER BY rank",
                           (full.run_id,)).fetchall()
        assert saved == [{"band": p.scored.band, "gated": p.scored.gated, "model": "F",
                          "cap_applied": p.scored.cap_applied} for p in full.results]
        saved_features = db.execute("SELECT features_json, missing_json FROM rerank_feature WHERE run_id = %s AND item_id = %s",
                                    (full.run_id, full.results[0].cv_id)).fetchone()
        assert saved_features == {"features_json": full.results[0].features.values,
                                  "missing_json": full.results[0].features.missing_reason}

        small = run(cv_ids=ids[:2], persist=False)
        shuffled = run(cv_ids=[ids[i] for i in (4, 2, 0, 3, 1)], persist=False)
        reverse = rerank_cv_to_jds(db, settings, kb_mini, ids[0], jd_ids=[jd.jd_id], reference_month="2025-10", persist=False)

        def pairs(result):
            return {p.cv_id: (p.scored.raw_score, p.scored.display_score) for p in result.results}

        assert pairs(full) == pairs(shuffled)
        assert {i: pairs(full)[i] for i in ids[:2]} == pairs(small)
        assert pairs(reverse) == {ids[0]: pairs(full)[ids[0]]}
        assert small.run_id is None

        labeled = [{"cv_id": ids[i], "jd_id": jd.jd_id, "grade": grade, "label_source": "test", "split": "dev"}
                   for i, grade in ((0, None), (1, 2))]
        exported = list(feature_rows(db, settings, kb_mini, labeled, "2025-10"))
        assert [row["cv_id"] for row in exported] == ids[:2]
        assert [row["grade"] for row in exported] == [None, 2]
        expected = {p.cv_id: p.features for p in small.results}
        for row in exported:
            values = expected[row["cv_id"]].values
            assert {name: row[name] for name in values} == values

        renamed = cv_ingest.ingest_one({**cv, "email": "renamed@example.com", "name": "Another Name"})
        assert renamed.status == "ok"
        renamed_id = str(renamed.cv_id)
        assert pairs(run(cv_ids=[renamed_id], persist=False))[renamed_id] == pairs(full)[ids[-1]]

        db.execute("DELETE FROM cv_span_tokens WHERE cv_id = %s", (ids[0],))
        repaired = run(cv_ids=[ids[0]], encoder=encoder)
        assert pairs(repaired)[ids[0]] == pairs(full)[ids[0]]
        assert db.execute("SELECT 1 FROM cv_span_tokens WHERE cv_id = %s LIMIT 1", (ids[0],)).fetchone()

        def fail(*args, **kwargs):
            raise RuntimeError("synthetic BERTScore failure")

        monkeypatch.setattr(bertscore_core, "score_top_k", fail)
        fallback = run(cv_ids=ids, N=1)
        assert fallback.model == "L" and fallback.degraded == "bertscore_unavailable"
        assert len(fallback.results) == 5 and len(fallback.top) == 1
        assert all(p.features.missing_reason["responsibility_coverage"] == "error" for p in fallback.results)
        assert db.execute("SELECT degraded FROM rerank_run WHERE run_id = %s",
                          (fallback.run_id,)).fetchone()["degraded"] == "bertscore_unavailable"
        assert db.execute("SELECT DISTINCT model FROM rerank_result WHERE run_id = %s",
                          (fallback.run_id,)).fetchall() == [{"model": "L"}]

        started, release = Event(), Event()

        def slow(*args, **kwargs):
            started.set()
            release.wait(timeout=2)
            return {}

        monkeypatch.setattr(bertscore_core, "score_top_k", slow)
        settings = load_settings(overrides={"rerank": {"ranker": ranker, "bertscore": {"timeout_s": 0.5}},
                                     "models": {"embed": {"key": encoder.key()}}})
        try:
            timed_out = run(cv_ids=ids, persist=False)
        finally:
            release.set()
        assert started.is_set()
        assert timed_out.model == "L" and timed_out.degraded == "bertscore_unavailable"
