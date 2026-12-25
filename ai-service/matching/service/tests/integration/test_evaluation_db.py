"""Nhan tong hop, bat bien va mau kiem tien xu ly tren fixture e2e."""

import copy
import json
from pathlib import Path

import pytest

from cvmatch.web_api.matching_service import MatchingService, config_and_encoder
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.knowledge_base.database_store import import_snapshot
from cvmatch.evaluation.fairness_invariance import TRANSFORMS, run_invariance
from cvmatch.evaluation.labels import load_graded, write_graded
from cvmatch.evaluation.preprocessing_quality import export_sample, score_sample

pytestmark = pytest.mark.db
FIX = Path(__file__).resolve().parents[1] / "fixtures"
E2E = FIX / "e2e"
GRADE = {"E2E-JAVA": {"java": 2, "python": 1, "fullstack": 1},
         "E2E-FE": {"frontend": 2, "fullstack": 1},
         "E2E-DATA": {"data": 2, "python": 1}}


def _load(d):
    return [(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in sorted(d.glob("*.json"))]


def _role(name):
    return name.split("_")[2].removesuffix(".json")


@pytest.fixture()
def env(fresh_db_url, tmp_path):
    migrate(fresh_db_url)
    with connect(fresh_db_url) as db_connection:
        version = import_snapshot(db_connection, FIX / "kb_mini")
    over = {"ontology_version": version}
    settings, enc = config_and_encoder(fake=True, overrides=over)
    with MatchingService(settings, url=fresh_db_url, encoder=enc, hmac_key="k") as svc:
        outs = svc.ingest_cvs(_load(E2E / "cv"))
        names = {o.cv_id: o.source for o in outs}
        for _, jd in _load(E2E / "jd"):
            svc.ingest_jd(jd)
        rows = []
        for jd_id, g in GRADE.items():
            for cid, n in names.items():
                grade = g.get(_role(n), 0)
                rows.append((jd_id, cid, grade, "r1"))
                # nguoi cham 2 lech o fullstack (1 -> 2) -> final 1 (lam tron xuong)
                rows.append((jd_id, cid, 2 if grade == 1 and _role(n) == "fullstack" else grade, "r2"))
        write_graded(tmp_path / "graded.csv", rows)
        rev = [(cid, jd_id, g.get(_role(n), 0), "r1") for jd_id, g in GRADE.items() for cid, n in names.items()]
        write_graded(tmp_path / "graded_rev.csv", rev)
        yield svc, fresh_db_url, tmp_path


def test_labels_and_kappa(env):
    from cvmatch.evaluation.labels import kappa_report

    *_, tmp = env
    lab = load_graded(tmp / "graded.csv")
    assert lab.queries == ["E2E-DATA", "E2E-FE", "E2E-JAVA"] and lab.n_disagree == 6     # 3 fullstack x 2 JD
    k = kappa_report(lab)
    assert k["raters"] == ["r1", "r2"] and 0.8 < k["kappa"] < 1.0


def test_invariance(env):
    svc, *_ = env
    base = [(n, cv) for n, cv in _load(E2E / "cv") if n.startswith(("cv_00", "cv_02", "cv_11", "cv_13", "cv_22"))]
    jds = [jd for _, jd in _load(E2E / "jd")]
    rep = run_invariance(svc, base, [copy.deepcopy(j) for j in jds], reference_month="2026-11")
    assert set(rep.by_transform) == set(TRANSFORMS)
    for t in TRANSFORMS:
        if t != "no_diacritics":
            assert rep.by_transform[t]["n_nonzero"] == 0, (t, [r for r in rep.rows if r["transform"] == t])
    assert rep.by_transform["no_diacritics"]["flag_rate"] == 1.0
    assert rep.ok() and "đạt" in rep.to_markdown()


def test_prep_sample(env):
    svc, url, *_, tmp = env
    with connect(url) as db_connection:
        info = export_sample(db_connection, tmp / "prep.jsonl", n_cv=5, n_jd=2)
    assert info == {"n_cv": 5, "n_jd": 2, "rows": 7}
    recs = [json.loads(x) for x in (tmp / "prep.jsonl").read_text(encoding="utf-8").splitlines()]
    for r in recs:                       # nguoi kiem "dien gold" = dung nhu he thong -> precision = recall = 1
        r["gold"] = {k: r["system"][k] for k in r["gold"]}
    (tmp / "prep.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in recs), encoding="utf-8")
    s = score_sample(tmp / "prep.jsonl")
    assert s["cv"]["skill_precision"] == 1.0 and s["cv"]["role_group_acc"] == 1.0 and s["jd"]["n"] == 2
