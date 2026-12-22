"""Sandbox local (tools/sandbox) tren Postgres that, FakeEncoder + KB mini."""

import copy
import json
import sys
from pathlib import Path

import pytest

from cvmatch.web_api.matching_service import MatchingService, config_and_encoder
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.knowledge_base.database_store import import_snapshot

SERVICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE / "tools"))

from sandbox.compare import run_compare  # noqa: E402

pytestmark = pytest.mark.db
E2E = SERVICE / "tests" / "fixtures" / "e2e"


@pytest.fixture()
def svc(fresh_db_url):
    migrate(fresh_db_url)
    with connect(fresh_db_url) as db_connection:
        version = import_snapshot(db_connection, SERVICE / "tests" / "fixtures" / "kb_mini")
    settings, enc = config_and_encoder(fake=True, overrides={"ontology_version": version})
    with MatchingService(settings, url=fresh_db_url, encoder=enc, hmac_key="k") as s:
        yield s


def _j(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def test_compare_near_identical_cvs(svc):
    jd = _j(E2E / "jd" / "e2e-java.json")
    cv = _j(E2E / "cv" / "cv_00_java.json")
    weaker = copy.deepcopy(cv)
    weaker["skills"] = weaker["skills"][:1]
    weaker["experiences"][0]["description"] = weaker["experiences"][0]["description"][:1]

    out = run_compare(svc, jd, [("A", cv), ("A copy", copy.deepcopy(cv)), ("weaker", weaker)])
    assert "error" not in out, out.get("error")
    assert [i["status"] for i in out["ingest"]] == ["ok", "ok", "ok"]   # email rieng: khong bi coi la trung
    cols = {c["label"]: c for c in out["columns"]}
    assert [c["label"] for c in out["columns"]] == ["A", "A copy", "weaker"]   # giu thu tu dau vao

    a, b, w = cols["A"], cols["A copy"], cols["weaker"]
    assert a["score"] == b["score"]
    assert a["features"].keys() == b["features"].keys()
    for key, value in a["features"].items():
        assert b["features"][key] == (None if value is None else pytest.approx(value, abs=1e-6))
    assert set(a["contributions"]) == {"pos", "neg"}
    for c in (a, w):
        assert c["explain"] and c["meta"] is not None and c["experiences"]
        assert set(c["features"]) >= set(out["config"]["features_enabled"])
        assert {r["criterion_id"] for r in c["criteria"]} == {r["criterion_id"] for r in out["jd"]["criteria"]}

    # Chay lai: lan chay moi la ung vien / tin moi, diem khong doi (khong lan voi du lieu lan truoc)
    again = run_compare(svc, jd, [("A", cv)])
    assert again["columns"][0]["score"] == a["score"]
    assert again["jd"]["jd_id"] != out["jd"]["jd_id"]


def test_compare_reports_invalid_cv(svc):
    jd = _j(E2E / "jd" / "e2e-java.json")
    out = run_compare(svc, jd, [("ok", _j(E2E / "cv" / "cv_00_java.json")), ("bad", {"experiences": "x"})])
    st = {i["label"]: i["status"] for i in out["ingest"]}
    assert st == {"ok": "ok", "bad": "invalid"}
    bad = next(c for c in out["columns"] if c["label"] == "bad")
    assert "score" not in bad
