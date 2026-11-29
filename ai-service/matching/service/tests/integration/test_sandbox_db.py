"""Sandbox local (tools/sandbox) tren Postgres that, FakeEncoder + KB mini."""

import copy
import json
import sys
from pathlib import Path

import pytest

from cvmatch.api.services import Services, config_and_encoder
from cvmatch.core.db import connect, migrate
from cvmatch.core.kb.store import import_snapshot

SERVICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE / "tools"))

from sandbox.compare import run_compare  # noqa: E402

pytestmark = pytest.mark.db
E2E = SERVICE / "tests" / "fixtures" / "e2e"


@pytest.fixture()
def svc(fresh_db_url):
    migrate(fresh_db_url)
    with connect(fresh_db_url) as conn:
        version = import_snapshot(conn, SERVICE / "tests" / "fixtures" / "kb_mini")
    cfg, enc = config_and_encoder(fake=True, overrides={"ontology_version": version})
    with Services(cfg, url=fresh_db_url, encoder=enc, hmac_key="k") as s:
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
    assert a["score"] == b["score"] and a["features"] == b["features"]       # chi khac email -> cung diem
    assert w["score"] <= a["score"]
    if a["contrib"]:                                                           # du feature: cong lai = 100 S_raw
        assert abs(sum(a["contrib"].values()) - 100 * a["score_raw"]) < 0.1
    for c in (a, w):
        assert c["explain"] and c["meta"] is not None and c["experiences"]
        assert set(c["features"]) >= set(out["config"]["features_enabled"])
        assert {r["resp_idx"] for r in c["resp"]} <= {r["idx"] for r in out["jd"]["responsibilities"]}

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
