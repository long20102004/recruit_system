"""T16: Luong D tren Postgres that (FakeEncoder, KB mini): CV -> JD, rerank chieu nguoc, giai thich ung vien,
JD vua dong bi loai, CV xem truoc khong de lai dau vet."""

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cvmatch.web_api.app import create_app
from cvmatch.web_api.matching_service import MatchingService, config_and_encoder
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.knowledge_base.database_store import import_snapshot

pytestmark = pytest.mark.db
FIX = Path(__file__).resolve().parents[1] / "fixtures"
E2E = FIX / "e2e"


def _load(d):
    return [(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in sorted(d.glob("*.json"))]


@pytest.fixture()
def svc(fresh_db_url):
    migrate(fresh_db_url)
    with connect(fresh_db_url) as db_connection:
        version = import_snapshot(db_connection, FIX / "kb_mini")
    settings, enc = config_and_encoder(fake=True, overrides={"ontology_version": version})
    with MatchingService(settings, url=fresh_db_url, encoder=enc, hmac_key="k") as s:
        outs = s.ingest_cvs(_load(E2E / "cv"))
        s.names = {o.cv_id: Path(o.source).name for o in outs}
        for _, jd in _load(E2E / "jd"):
            assert s.ingest_jd(jd).status == "ok"
        yield s


def _cv_of(svc, prefix):
    return next(c for c, n in svc.names.items() if n.startswith(prefix))


def test_reverse_ranking_rrf_and_explain(svc):
    assert svc.health()["n_jd_open"] == 3
    cv = _cv_of(svc, "cv_14_frontend")
    m = svc.match_cv(cv, reference_month="2026-11")
    assert {it["jd_id"] for it in m.items} == {"E2E-FE", "E2E-JAVA", "E2E-DATA"}
    assert all(set(it) >= {"jd_id", "jd_version", "score", "band", "gated"} for it in m.items)
    with svc.connect() as db_connection:
        mr = db_connection.execute("SELECT direction, query_id, k FROM match_run WHERE run_id = %s",
                          (m.retrieve_run_id,)).fetchone()
        rr = db_connection.execute("SELECT direction, config_json FROM rerank_run WHERE run_id = %s", (m.run_id,)).fetchone()
    assert (mr["direction"], mr["query_id"], mr["k"]) == ("cv_to_jd", cv, svc.settings.retrieve.modes.cv_to_jd.K)
    assert rr["direction"] == "cv_to_jd" and rr["config_json"]["mode"] == "cv_to_jd"
    e = svc.explain(m.run_id, "E2E-FE")
    assert e["audience"] == "candidate" and e["jd_id"] == "E2E-FE" and e["cv_id"] == cv
    assert e["text"].startswith("Mức phù hợp với vị trí này:") and "/100" not in e["text"]
    assert set(e["sections"]) >= {"skills", "met", "missing", "uncovered", "off_topic"}


def test_closed_jd_dropped(svc, monkeypatch):
    cv = _cv_of(svc, "cv_00_java")
    import cvmatch.web_api.matching_service as S

    real = S.rerank_cv_to_jds

    def close_after_retrieve(db_connection, *args, **kw):
        res = real(db_connection, *args, **kw)
        db_connection.execute("UPDATE jd SET status = 'closed' WHERE jd_id = 'E2E-JAVA'")   # dong ngay sau khi tinh
        return res

    monkeypatch.setattr(S, "rerank_cv_to_jds", close_after_retrieve)
    m = svc.match_cv(cv, reference_month="2026-11")
    assert "E2E-JAVA" not in [it["jd_id"] for it in m.items]
    assert any(w["code"] == "jd_closed" for w in m.warnings)


def test_api_and_preview_leaves_no_trace(svc):
    with TestClient(create_app(svc)) as c:
        cv = _cv_of(svc, "cv_14_frontend")
        r = c.post(f"/match/cv/{cv}", json={"N": 2, "ref_ym": "2026-11"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body["items"]) == 2 and body["cv_id"] == cv
        e = c.get(f"/match/{body['run_id']}/jd/{body['items'][0]['jd_id']}/explain")
        assert e.status_code == 200 and e.json()["audience"] == "candidate"
        assert c.post("/match/cv/00000000-0000-0000-0000-000000000000").status_code == 404

        with svc.connect() as db_connection:
            before = {t: db_connection.execute(f"SELECT count(*) AS n FROM {t}").fetchone()["n"]
                      for t in ("cv", "cv_bullet", "ingest_log", "match_run", "rerank_run")}
        new_cv = copy.deepcopy(dict(_load(E2E / "cv"))["cv_14_frontend.json"])
        new_cv["summary"] = "Frontend developer, đã làm React và TypeScript nhiều năm"
        new_cv["experiences"][0]["description"] = ["Xây dựng giao diện quản trị bằng React và TypeScript cho khách hàng"]
        p = c.post("/match/cv:preview", json={"cv": new_cv, "ref_ym": "2026-11"})
        assert p.status_code == 200, p.text
        pj = p.json()
        assert pj["status"] == "ok" and "E2E-FE" in {item["jd_id"] for item in pj["items"]}
        assert len(pj["explanations"]) == len(pj["items"]) and all("/100" not in e["text"] for e in pj["explanations"])
        with svc.connect() as db_connection:
            after = {t: db_connection.execute(f"SELECT count(*) AS n FROM {t}").fetchone()["n"] for t in before}
        assert after == before                                             # khong con du lieu tam
        assert c.get("/health").json()["n_cv"] == len(svc.names)          # CV tam khong vao chi muc
        assert c.get("/health").json()["n_jd_open"] == 3
