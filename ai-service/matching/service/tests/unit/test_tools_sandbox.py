"""Sandbox local (tools/sandbox): phan khong can DB."""

import json
import sys
from pathlib import Path

import pytest

SERVICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE / "tools"))

from sandbox.compare import prepare_cv, prepare_jd  # noqa: E402
from sandbox.server import list_samples, read_sample  # noqa: E402


def test_prepare_cv_unwraps_envelope_and_sets_run_email():
    env = json.loads((SERVICE / "tests/fixtures/module1/m1_envelope_backend_intern.json").read_text(encoding="utf-8"))
    d = prepare_cv(env, "abc", 1)
    assert "message" not in d and "experience" in d
    assert d["email"] == "sbx-abc-1@sandbox.local"
    assert env.get("email") is None                      # khong sua dau vao


def test_prepare_cv_rejects_non_object():
    with pytest.raises(ValueError):
        prepare_cv([1, 2], "t", 0)


def test_prepare_jd_overrides_id_and_status():
    d = prepare_jd({"jd_id": "X", "status": "draft", "title": "Dev"}, "abc")
    assert d == {"jd_id": "SBX-abc", "status": "open", "title": "Dev"}


def test_samples_listed_and_path_traversal_blocked():
    s = list_samples()
    assert s["cv"] and s["jd"]
    assert isinstance(read_sample(s["jd"][0]["id"]), dict)
    with pytest.raises(FileNotFoundError):
        read_sample("cv:fixtures/e2e:../jd/e2e-java.json")


def test_run_endpoint_reads_json_body(monkeypatch):
    """Body /api/run phai la JSON body (khong bi hieu nham thanh query param), loi dau vao -> 400."""
    from fastapi.testclient import TestClient

    import sandbox.compare as cmp
    from sandbox.server import create_app

    seen = {}

    def fake_run(svc, jd, cvs, *, reference_month=None):
        seen.update(jd=jd, cvs=cvs, reference_month=reference_month)
        if not jd:
            raise ValueError("JD rong")
        return {"columns": []}

    monkeypatch.setattr(cmp, "run_compare", fake_run)
    c = TestClient(create_app(object(), {}))
    r = c.post("/api/run", json={"jd": {"title": "Dev"}, "cvs": [{"label": "A", "data": {"skills": []}}],
                                 "ref_ym": "2026-11"})
    assert r.status_code == 200, r.text
    assert seen == {"jd": {"title": "Dev"}, "cvs": [("A", {"skills": []})], "reference_month": "2026-11"}
    assert c.post("/api/run", json={"jd": {}, "cvs": [{"label": "A", "data": {}}]}).status_code == 400
    assert c.post("/api/run", json={"jd": {}, "cvs": []}).status_code == 422
    assert c.get("/").status_code == 200 and c.get("/static/app.js").status_code == 200


def test_sandbox_not_in_docker_image():
    ignore = (SERVICE / ".dockerignore").read_text(encoding="utf-8").split()
    docker = (SERVICE / "Dockerfile").read_text(encoding="utf-8")
    assert "tools" in ignore
    assert "COPY tools" not in docker and "COPY . " not in docker
