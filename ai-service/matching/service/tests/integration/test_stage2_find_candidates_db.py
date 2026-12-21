"""Nap CV/JD v2 va kiem tra cac nhanh tren Postgres + pgvector."""

from contextlib import contextmanager

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.cv.cv_import_service import CvIngestor
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import JdIngestor
from cvmatch.stage2_find_candidates.find_candidates import retrieve_cv_to_jds, retrieve_jd_to_cvs

pytestmark = pytest.mark.db


@pytest.fixture
def corpus(fresh_db_url, kb_mini):
    migrate(fresh_db_url)
    settings = load_settings(overrides={"models": {"embed": {"key": "fake-bge-m3@5617a9f61b"}}})
    context = CvContext.create(settings, kb_mini, hmac_key="test", ingest_ym="2026-11")
    encoder = FakeEncoder(key="fake-bge-m3@5617a9f61b")

    def cv(name, text, *, title="Systems Specialist", skills=(), location=None, start="2021-01"):
        return name, {"email": f"{name}@example.com", "location": location, "skills": list(skills),
                      "experiences": [{"title": title, "start": start, "end": "2023-12",
                                       "description": [text]}]}

    inputs = [
        cv("role", "Built and maintained internal payment services.", title="Java Developer", location="Ha Noi"),
        cv("raw", "Operated windows server for the entire company."),
        cv("symbols", "Maintained C++ desktop tooling and .NET applications."),
        cv("js", "Built JavaScript dashboards for internal customers."),
        cv("child", "Built Spring Boot services for payment processing."),
        cv("listed", "Created internal documentation and ran onboarding.", skills=["Spring Boot", "Windows Server"]),
        cv("negated", "No experience working with Windows Server systems."),
        cv("undated", "Created internal documentation for product teams.", start=None),
    ]
    jds = [
        {"jd_id": "backend", "title": "Backend Developer",
         "skills": ["Windows Server", "C++", ".NET", "Java"],
         "responsibilities": ["Build software services for our internal customers."], "location": "Ha Noi"},
        {"jd_id": "alt", "title": "Systems Specialist", "skills": ["Windows Server"],
         "location": "Da Nang", "work_mode": "hybrid"},
        {"jd_id": "expired", "title": "Systems Specialist", "skills": ["Windows Server"],
         "expires_at": "2000-01-01T00:00:00Z"},
        {"jd_id": "closed", "title": "Systems Specialist", "skills": ["Windows Server"], "status": "closed"},
        {"jd_id": "raw-java", "title": "Systems Specialist", "skills": ["Java"], "status": "draft"},
    ]
    with connect(fresh_db_url) as db:
        imported = CvIngestor(db, context, encoder).ingest_many(inputs)
        assert [out.status for out in imported] == ["ok"] * len(inputs)
        ids = {name: str(out.cv_id) for (name, _), out in zip(inputs, imported)}
        for jd in jds:
            outcome = JdIngestor(db, context, encoder).ingest_one(jd)
            assert outcome.status == "ok", outcome.detail
        # Ky hieu co trong kb_mini. Gan option raw de kiem tra dung duong full-text.
        for before, after in (("S0013", "C++"), ("S0017", ".NET")):
            db.execute("""
                UPDATE jd_criterion SET fields = jsonb_set(fields, '{options}', jsonb_build_array(
                    jsonb_build_object('raw_term', %s::text)))
                WHERE jd_id = 'backend' AND type = 'skill_group'
                  AND fields->'options' @> jsonb_build_array(jsonb_build_object('concept_id', %s::text))
                """, (after, before))
            db.execute("DELETE FROM jd_skill_requirement WHERE jd_id = 'backend' AND concept_id = %s", (before,))
        db.execute("""
            UPDATE jd_criterion SET fields = jsonb_set(fields, '{options}', '[{"raw_term": "Java"}]')
            WHERE jd_id = 'raw-java' AND type = 'skill_group'
            """)
        yield db, settings, ids


def test_jd_branches_are_deterministic_and_persist(corpus, kb_mini):
    db, settings, ids = corpus
    args = db, settings, kb_mini, "backend"
    first = retrieve_jd_to_cvs(*args, views=["dense"])
    second = retrieve_jd_to_cvs(*args, persist=False, exclude_cv_ids=["not-a-uuid"])
    assert first.candidates == second.candidates
    assert first.config_hash == second.config_hash
    assert {"code": "views_ignored"} in first.warnings
    assert second.run_id is None

    by_id = {row["item_id"]: row for row in first.candidates}
    assert by_id[ids["role"]]["score_role"] > 0
    assert by_id[ids["raw"]]["score_skill"] == pytest.approx(1 / 4)
    assert by_id[ids["symbols"]]["score_skill"] == pytest.approx(2 / 4)
    assert by_id[ids["child"]]["score_skill"] == pytest.approx(0.8 / 4)
    assert by_id[ids["listed"]]["score_skill"] == pytest.approx(0.6 / 4)
    assert by_id[ids["negated"]]["rank_skill"] is None
    assert by_id[ids["js"]]["rank_skill"] is None
    raw_java = retrieve_jd_to_cvs(db, settings, kb_mini, "raw-java", persist=False)
    assert next(row for row in raw_java.candidates if row["item_id"] == ids["js"])["rank_skill"] is None
    assert db.execute("SELECT count(*) AS n FROM match_run").fetchone()["n"] == 1
    stored = db.execute("SELECT config_hash, config_json FROM match_run WHERE run_id = %s",
                        (first.run_id,)).fetchone()
    assert stored["config_hash"] == first.config_hash
    assert stored["config_json"]["branch_stats"] == first.branch_stats
    candidates = db.execute("""
        SELECT item_id, final_rank, rrf FROM retrieval_candidate WHERE run_id = %s ORDER BY final_rank
        """, (first.run_id,)).fetchall()
    assert [row["item_id"] for row in candidates] == [row["item_id"] for row in first.candidates]
    assert [row["final_rank"] for row in candidates] == list(range(1, len(candidates) + 1))
    assert all(row["rrf"] is not None for row in candidates)


def test_applicant_bypass_versions_and_missing_filters(corpus, kb_mini):
    db, settings, ids = corpus
    db.execute("UPDATE cv SET pipeline_version = 'older' WHERE cv_id = %s", (ids["js"],))
    db.execute("UPDATE cv SET is_latest = false WHERE cv_id = %s", (ids["negated"],))
    db.execute("UPDATE cv SET status = 'deleted' WHERE cv_id = %s", (ids["child"],))
    db.execute("UPDATE cv SET raw_json = raw_json || '{\"searchable\": false}' WHERE cv_id = %s", (ids["raw"],))
    args = db, settings, kb_mini, "backend"
    bypass = retrieve_jd_to_cvs(*args, mode="applicant", include_cv_ids=list(ids.values()), K=1,
                                exclude_cv_ids=[ids["listed"]])
    assert [row["item_id"] for row in bypass.candidates] == sorted(
        ids[name] for name in ("role", "raw", "symbols", "undated"))
    assert all(row["rrf"] is None for row in bypass.candidates)
    assert {stat["reason"] for stat in bypass.branch_stats.values()} == {"applicant_bypass"}
    assert db.execute("SELECT count(*) AS n FROM retrieval_candidate WHERE run_id = %s AND rrf IS NULL",
                      (bypass.run_id,)).fetchone()["n"] == 4

    filtered = retrieve_jd_to_cvs(*args, exclude_cv_ids=[ids["symbols"]], persist=False,
                                  hard_filters={"location": "Da Nang", "min_years": 4})
    assert [row["item_id"] for row in filtered.candidates] == [ids["undated"]]


def test_reverse_and_parallel_semantic_backfill(corpus, kb_mini, fresh_db_url):
    db, settings, ids = corpus
    args = db, settings, kb_mini, ids["raw"]
    assert not retrieve_cv_to_jds(*args, persist=False).candidates
    db.execute("UPDATE cv SET recommendable = true WHERE cv_id = %s", (ids["raw"],))
    reverse = retrieve_cv_to_jds(*args, hard_filters={"work_mode": "hybrid"})
    by_id = {row["item_id"]: row for row in reverse.candidates}
    assert set(by_id) == {"backend", "alt"}
    assert by_id["alt"]["score_skill"] == 1.0
    assert by_id["backend"]["score_skill"] == pytest.approx(1 / 4)
    assert all(row["rank_sem"] is not None for row in reverse.candidates)
    assert not retrieve_cv_to_jds(*args, exclude_jd_ids=["backend", "alt"], persist=False).candidates

    class Pool:
        max_size = 3

        @contextmanager
        def connection(self):
            with connect(fresh_db_url) as db_connection:
                yield db_connection

    raw_settings = settings.model_dump()
    raw_settings["retrieve"]["modes"]["sourcing"]["L"] = 1
    raw_settings["retrieve"]["semantic"]["exact_below"] = 0
    settings = type(settings).model_validate(raw_settings)
    parallel = retrieve_jd_to_cvs(Pool(), settings, kb_mini, "backend", K=6, persist=False)
    sequential = retrieve_jd_to_cvs(db, settings, kb_mini, "backend", K=6, persist=False)
    assert parallel.candidates == sequential.candidates
    assert len(parallel.candidates) == 6
    assert parallel.branch_stats["sem"]["backfill"]
    assert parallel.branch_stats["sem"]["initial_rows"] == 1


def test_role_score_uses_target_range_both_directions(corpus, kb_mini):
    """M12 D-2: diem Role = rel x fit theo khoang muc tieu, giong nhau o hai chieu."""
    db, settings, ids = corpus
    # "role": Java Developer 2021-01..2023-12 = 36 thang Backend. JD khong nam / cap bac -> bao hoa 24 thang -> 1,0.
    jd_side = {r["item_id"]: r for r in retrieve_jd_to_cvs(db, settings, kb_mini, "backend", persist=False).candidates}
    assert jd_side[ids["role"]]["score_role"] == pytest.approx(1.0)
    db.execute("UPDATE jd_meta SET min_years = 5 WHERE jd_id = 'backend'")   # [60, 96] -> 36 / 60
    jd_side = {r["item_id"]: r for r in retrieve_jd_to_cvs(db, settings, kb_mini, "backend", persist=False).candidates}
    assert jd_side[ids["role"]]["score_role"] == pytest.approx(0.6)
    db.execute("UPDATE cv SET recommendable = true WHERE cv_id = %s", (ids["role"],))
    cv_side = {r["item_id"]: r for r in retrieve_cv_to_jds(db, settings, kb_mini, ids["role"], persist=False).candidates}
    assert cv_side["backend"]["score_role"] == pytest.approx(0.6)
