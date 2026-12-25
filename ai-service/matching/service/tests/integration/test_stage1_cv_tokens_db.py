"""Matching v2 (plan M02): bang chi muc + ma tran token ghi cung giao dich nap CV; xoa CV xoa het."""

import copy
import json
from pathlib import Path

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.shared.bertscore.stored_tokens import unpack_tokens
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.cv.cv_import_service import CvIngestor, delete_cv

pytestmark = pytest.mark.db
FIX = Path(__file__).resolve().parents[1] / "fixtures"
SAMPLE = json.loads((FIX / "cv" / "cv_sample.json").read_text(encoding="utf-8"))
V2_TABLES = ("cv_role_fit", "cv_skill_evidence", "cv_text_search", "cv_span_tokens")


@pytest.fixture()
def db(fresh_db_url):
    migrate(fresh_db_url)
    with connect(fresh_db_url) as db_connection:
        yield db_connection


@pytest.fixture()
def ingestor(db):
    context = CvContext.create(load_settings(), KBSnapshot.from_dir(FIX / "kb_mini"), hmac_key="k", ingest_ym="2026-11")
    return CvIngestor(db, context, FakeEncoder(key="fake-bge-m3@5617a9f61b"))


def n(db_connection, table, cv_id):
    return db_connection.execute(f"SELECT count(*) AS n FROM {table} WHERE cv_id = %s", (cv_id,)).fetchone()["n"]


def test_v2_rows_written_and_deleted(db, ingestor):
    (o,) = ingestor.ingest_many([("s", copy.deepcopy(SAMPLE))])
    assert o.status == "ok"
    cid = o.cv_id
    assert {t: n(db, t, cid) for t in V2_TABLES} == {"cv_role_fit": 2, "cv_skill_evidence": 5, "cv_text_search": 1,
                                                    "cv_span_tokens": 3}
    b = db.execute("SELECT * FROM cv_bullet WHERE cv_id = %s ORDER BY pos", (cid,)).fetchall()
    assert [r["span_id"] for r in b] == ["E0-b0", "E0-b1"]
    assert not {"action", "ownership"} & set(b[0])                  # migration 014: khong con dong tu / so huu
    assert b[0]["concepts"] == ["S0002"]
    e = db.execute("SELECT env_tags, domain FROM cv_experience WHERE cv_id = %s", (cid,)).fetchone()
    assert e["domain"] == "fintech"
    m = db.execute("SELECT total_exp_months, total_exp_dated FROM cv_meta WHERE cv_id = %s", (cid,)).fetchone()
    assert (m["total_exp_months"], m["total_exp_dated"]) == (56, True)
    rf = db.execute("SELECT relevant_months FROM cv_role_fit WHERE cv_id = %s AND target_group = 'Backend'",
                    (cid,)).fetchone()
    assert rf["relevant_months"] == 56
    # full-text: cum day du tren tsv_work, ky nang chi liet ke tren tsv_skills
    hit = db.execute("SELECT (tsv_work @@ phraseto_tsquery('simple', 'spring boot')) AS w,"
                     " (tsv_skills @@ phraseto_tsquery('simple', 'docker')) AS s,"
                     " (tsv_work @@ phraseto_tsquery('simple', 'docker')) AS w2 FROM cv_text_search WHERE cv_id = %s",
                     (cid,)).fetchone()
    assert (hit["w"], hit["s"], hit["w2"]) == (True, True, False)
    t = db.execute("SELECT n_tokens, tokens_json, emb, model_rev FROM cv_span_tokens WHERE cv_id = %s"
                   " AND span_key = 'E0-b0'", (cid,)).fetchone()
    assert t["model_rev"].startswith("fake-bge-m3@5617a9f61b/L24/512")
    assert unpack_tokens(t["n_tokens"], t["tokens_json"], t["emb"]).emb.shape == (t["n_tokens"], 1024)

    assert delete_cv(db, cid)
    assert {t: n(db, t, cid) for t in V2_TABLES} == dict.fromkeys(V2_TABLES, 0)
