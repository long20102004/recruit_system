"""Nap CV/JD roi doc va cham tieu chi cung tren Postgres."""

from uuid import uuid4

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.cv.cv_import_service import CvIngestor
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import JdIngestor
from cvmatch.stage3_score_and_rank.criteria import load_criteria
from cvmatch.stage3_score_and_rank.step3_criterion_status import status_of_structured_criteria
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import load_cv_facts, raw_terms_for

pytestmark = pytest.mark.db


def test_load_and_score_ingested_criteria(fresh_db_url, kb_mini):
    migrate(fresh_db_url)
    settings = load_settings()
    context = CvContext.create(settings, kb_mini, hmac_key="test", ingest_ym="2025-10")
    encoder = FakeEncoder(key="fake-bge-m3@5617a9f61b")
    cv = {
        "email": "facts@example.com",
        "skills": ["Oracle Database"],
        "experiences": [{
            "title": "Backend Developer", "company": "Fintech bank",
            "start": "2025-01", "end": "2025-06", "technologies": ["Docker"],
            "description": ["Built Kafka event streams in production.",
                            "Operated Windows Server across the organization.",
                            "No experience working with FreeBSD systems."],
        }],
        "projects": [{
            "name": "Event tooling", "kind": "team", "start": "2025-04", "end": "2025-09",
            "description": ["Built Kafka tooling for event replay."],
        }],
        "education": [{"level": "college", "major": "Computer Science", "end": "2020"}],
        "languages": ["TOEIC 550"],
        "certificates": [{"name": "AWS Certified Solutions Architect Associate"}],
    }
    jd = {
        "jd_id": "facts-backend",
        "title": "Backend Developer",
        "skills": ["Docker", "Windows Server", "Oracle Database", "FreeBSD"],
        "requirements": [
            "6 months of experience",
            "6 months of experience as a Backend Developer",
            "9 months of experience with Kafka",
            "6 months of experience with Kafka in production",
            "6 months of experience with Windows Server",
            "Experience in fintech",
            "Bachelor's degree in Computer Science or equivalent experience",
            "AWS SAA certification",
            "IELTS 5.5",
        ],
        "responsibilities": ["Build event processing services for customers."],
    }
    with connect(fresh_db_url) as db:
        imported = CvIngestor(db, context, encoder).ingest_one(cv)
        assert imported.status == "ok", imported
        jd_out = JdIngestor(db, context, encoder).ingest_one(jd)
        assert jd_out.status == "ok", jd_out.detail
        criteria = load_criteria(db, jd_out.jd_id, jd_out.version)
        keys = [imported.cv_id, imported.cv_id, str(uuid4())]
        loaded = load_cv_facts(db, keys, raw_terms=raw_terms_for(criteria), settings=settings)

    cv_id = str(imported.cv_id)
    assert list(loaded) == [cv_id]
    facts = loaded[cv_id]
    assert (facts.total_exp_months, facts.total_exp_dated) == (6, True)
    assert facts.experiences[0].bullets[0].span_id == "E0-b0"
    assert facts.experiences[1].bullets[0].span_id == "P0-b0"
    statuses = status_of_structured_criteria(criteria, facts, settings=settings, snapshot=kb_mini, reference_month="2025-10")

    def result(kind, **fields):
        (criterion,) = [c for c in criteria if c.type == kind and all(c.fields.get(k) == v for k, v in fields.items())]
        return statuses[criterion.criterion_id]

    assert set(statuses) == {c.criterion_id for c in criteria if c.type not in ("title_level", "responsibility")}
    assert result("skill_group", options=[{"concept_id": "S0019"}]).value["level"] == 1.0
    for raw, expected in [("windows server", "met"), ("oracle database", "partial"), ("freebsd", "not_met")]:
        assert result("skill_group", options=[{"raw_term": raw}]).status == expected
    assert result("skill_group", options=[{"raw_term": "freebsd"}]).evidence == [{"span_id": "E0-b2"}]
    assert result("experience_total").value["months"] == 6
    assert result("experience_relevant").value["months"] == 6
    kafka = result("skill_duration", concept_id="S0021")
    assert (kafka.status, kafka.value["months"]) == ("met", 9)
    assert kafka.evidence == [{"span_id": "E0-b0"}, {"span_id": "P0-b0"}]
    assert result("skill_duration", raw_term="windows server").evidence == [{"span_id": "E0-b1"}]
    assert result("context_duration").value["months"] == 6
    assert result("domain").status == "met"
    assert result("education").value["threshold"] == settings.rerank.education.equivalent_default_months
    assert result("education").status == "not_met"
    assert result("certification").status == "met"
    assert result("language").status == "partial"
