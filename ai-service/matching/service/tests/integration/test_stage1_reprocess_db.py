"""T05 (phan con thieu): reprocess cv --from A5|A8|A10, reprocess jd - ghi song song, ban cu van match duoc."""

import copy
import json
import shutil
from pathlib import Path

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.knowledge_base.database_store import import_snapshot
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.cv.cv_import_service import CvIngestor, delete_cv
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import JdIngestor
from cvmatch.stage1_prepare_documents.reprocess_all import reprocess_cvs, reprocess_jds
from cvmatch.stage2_find_candidates.find_candidates import QueryNotReady, retrieve_jd_to_cvs

pytestmark = pytest.mark.db
FIX = Path(__file__).resolve().parents[1] / "fixtures"
E2E = FIX / "e2e"
K1 = "fake-bge-m3@5617a9f61b"


def _cvs():
    return [(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in sorted((E2E / "cv").glob("*.json"))][:8]


def _ctx(kb_snapshot, key):
    settings = load_settings(overrides={"ontology_version": kb_snapshot.ontology_version, "models": {"embed": {"key": key}}})
    return settings, CvContext.create(settings, kb_snapshot, hmac_key="k", ingest_ym="2026-11")


@pytest.fixture()
def env(fresh_db_url, tmp_path):
    migrate(fresh_db_url)
    kb2 = tmp_path / "kb2"
    shutil.copytree(FIX / "kb_mini", kb2)
    man = json.loads((kb2 / "manifest.json").read_text(encoding="utf-8"))
    man["ontology_version"] = "kb-mini-test-2"
    (kb2 / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    with connect(fresh_db_url) as db_connection:
        import_snapshot(db_connection, FIX / "kb_mini")
        import_snapshot(db_connection, kb2)
    s1, s2 = KBSnapshot.from_dir(FIX / "kb_mini"), KBSnapshot.from_dir(kb2)
    cfg1, ctx1 = _ctx(s1, K1)
    enc1 = FakeEncoder(key=K1)
    with connect(fresh_db_url) as db_connection:
        outs = CvIngestor(db_connection, ctx1, enc1).ingest_many(_cvs())
        jd = json.loads((E2E / "jd" / "e2e-java.json").read_text(encoding="utf-8"))
        assert JdIngestor(db_connection, ctx1, enc1).ingest_one(copy.deepcopy(jd)).status == "ok"
        yield db_connection, (cfg1, ctx1, enc1), s2, outs, jd


def test_reprocess_a5_parallel_and_reuse(env):
    db_connection, (cfg1, ctx1, enc1), s2, outs, jd = env
    cfg2, ctx2 = _ctx(s2, K1)
    rep = reprocess_cvs(db_connection, ctx2, enc1, from_step="A5")
    assert rep.n_candidates == 8 and rep.n_done == 8 and rep.n_failed == 0
    assert rep.reused_doc_vectors == 8 and rep.embedded_texts == 0         # A5: giu toan bo vector
    # chay lai: khong con gi de lam (idempotent)
    assert reprocess_cvs(db_connection, ctx2, enc1, from_step="A5").n_candidates == 0
    r1 = retrieve_jd_to_cvs(db_connection, cfg1, ctx1.snapshot, "E2E-JAVA", persist=False)
    assert r1.query_version == 1 and len(r1.candidates) == 8
    with pytest.raises(QueryNotReady):
        retrieve_jd_to_cvs(db_connection, cfg2, s2, "E2E-JAVA", persist=False)
    assert reprocess_jds(db_connection, ctx2, enc1).n_done == 1
    r2 = retrieve_jd_to_cvs(db_connection, cfg2, s2, "E2E-JAVA", persist=False)
    assert r2.query_version == 2 and len(r2.candidates) == 8
    assert not {r["item_id"] for r in r1.candidates} & {r["item_id"] for r in r2.candidates}
    # nap lai dung file goc o cau hinh moi -> duplicate (da co ban o bo khoa moi), khong tao them
    (o,) = CvIngestor(db_connection, ctx2, enc1).ingest_many(_cvs()[:1])
    assert o.status == "duplicate" and o.cv_id in {r["item_id"] for r in r2.candidates}
    # xoa CV -> xoa ca ban song song
    victim = outs[0].cv_id
    assert delete_cv(db_connection, victim)
    n = db_connection.execute("SELECT count(*) AS n FROM cv WHERE status = 'active' AND content_hash ="
                     " (SELECT content_hash FROM cv WHERE cv_id = %s)", (victim,)).fetchone()["n"]
    assert n == 0


def test_reprocess_a10_new_model(env):
    db_connection, (cfg1, ctx1, enc1), s2, outs, jd = env
    k2 = "fake-other-model@1"
    cfg3, ctx3 = _ctx(KBSnapshot.from_dir(FIX / "kb_mini"), k2)
    enc2 = FakeEncoder(key=k2)
    rep = reprocess_cvs(db_connection, ctx3, enc2, from_step="A5")          # model khac -> khong dung lai vector du --from A5
    assert rep.n_done == 8 and rep.reused_doc_vectors == 0 and rep.embedded_texts == 8 and rep.embedded_token_spans > 0
    models = {r["embed_model"] for r in db_connection.execute("SELECT DISTINCT embed_model FROM cv_vector")}
    assert models == {K1, k2}


def test_reprocess_a8_recompute_changed_text(env):
    db_connection, (cfg1, ctx1, enc1), s2, outs, jd = env
    cfg4 = load_settings(overrides={"ontology_version": "kb-mini-test", "models": {"embed": {"key": K1}},
                                  "prep": {"version": "prep-9.9-test"}})
    ctx4 = CvContext.create(cfg4, KBSnapshot.from_dir(FIX / "kb_mini"), hmac_key="k", ingest_ym="2026-11")
    rep = reprocess_cvs(db_connection, ctx4, enc1, from_step="A8")
    # cung ham chuan hoa -> gach giong het -> dung lai vector gach. Matching v2 (M02): vector tai lieu tinh tu
    # `embed_text` (khong luu) nen --from A8 luon tinh lai vector tai lieu
    assert rep.n_done == 8 and rep.reused_doc_vectors == 0 and rep.embedded_texts == 8
    assert rep.embedded_token_spans > 0
