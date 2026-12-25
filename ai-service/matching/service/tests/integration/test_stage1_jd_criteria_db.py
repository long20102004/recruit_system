"""Ghi va doc lai tieu chi, posting va ma tran token JD v2 tren Postgres."""

import json
from pathlib import Path

import numpy as np
import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.stage3_score_and_rank.step2_bertscore import SCORED_TYPES
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.shared.bertscore.stored_tokens import unpack_tokens
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import JdIngestor, build_jd_record

pytestmark = pytest.mark.db
FIX = Path(__file__).resolve().parents[1] / "fixtures" / "jd_criteria"


def test_ingest_jd_v2_tables(fresh_db_url, kb_mini):
    migrate(fresh_db_url)
    settings = load_settings()
    context = CvContext.create(settings, kb_mini, hmac_key="test")
    enc = FakeEncoder(key="fake-bge-m3@5617a9f61b")
    raw = json.loads((FIX / "jd_crit_02_payment_backend.json").read_text(encoding="utf-8"))
    raw.pop("skills")   # M12 D-1: chi JD khong co `skills` moi doan nhom OR tu cau yeu cau
    expected = build_jd_record(raw, context)
    with connect(fresh_db_url) as db:
        outcome = JdIngestor(db, context, enc).ingest_one(raw)
        assert outcome.status == "ok", outcome.detail
        key = (outcome.jd_id, outcome.version)
        query = db.execute("SELECT target_groups, query_text FROM jd_query WHERE jd_id = %s AND version = %s",
                           key).fetchone()
        assert query == {"target_groups": expected.target_groups, "query_text": expected.query_text_v2}
        criteria = db.execute("SELECT * FROM jd_criterion WHERE jd_id = %s AND version = %s", key).fetchall()
        assert {c["criterion_id"]: c for c in criteria} == {c.criterion_id: c.model_dump() for c in expected.criteria}
        postings = db.execute("SELECT concept_id, group_no, required FROM jd_skill_requirement"
                              " WHERE jd_id = %s AND version = %s ORDER BY group_no, concept_id", key).fetchall()
        assert postings == sorted((p.model_dump() for p in expected.skill_requirements),
                                  key=lambda p: (p["group_no"], p["concept_id"]))
        by_group = {}
        for s in postings:
            by_group.setdefault(s["group_no"], []).append((s["concept_id"], s["required"]))
        assert [("S0001", True), ("S0030", True)] in by_group.values()
        tokens = db.execute("SELECT * FROM jd_criterion_tokens WHERE jd_id = %s AND version = %s", key).fetchall()
        assert {r["criterion_id"] for r in tokens} == {
            c.criterion_id for c in expected.criteria if c.type in ("title_level", *SCORED_TYPES)
        }
        for t in tokens:
            assert t["model_rev"] == "fake-bge-m3@5617a9f61b/L24/512/mask1/alias1"
            assert isinstance(t["tokens_json"], list) and t["n_tokens"] > 0
            assert unpack_tokens(t["n_tokens"], t["tokens_json"], t["emb"]).emb.shape == (t["n_tokens"], 1024)

        vec = db.execute("SELECT dense FROM jd_vector WHERE jd_id = %s AND version = %s", key).fetchone()
        q = enc.encode([expected.query_text_v2], max_tokens=settings.retrieve.semantic.max_tokens)
        np.testing.assert_array_equal(vec["dense"].to_numpy(), q.dense[0].astype(np.float16))
