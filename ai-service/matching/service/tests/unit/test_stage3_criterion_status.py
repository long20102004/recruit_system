"""Bang trang thai tieu chi cung v2 tren du lieu co cau truc, khong can DB."""

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.text_tools.education_and_languages import LanguageTests
from cvmatch.shared.work_timeline import Period
from cvmatch.stage3_score_and_rank.criteria import Criterion
from cvmatch.stage3_score_and_rank.step3_criterion_status import status_of_structured_criteria, skill_and_status
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Bullet, CvFacts, Education, Experience, Language, SkillEvidence


@pytest.fixture
def settings():
    return load_settings()


@pytest.fixture
def assess(settings, kb_mini):
    def run(facts, *criteria):
        return status_of_structured_criteria(list(criteria), facts, settings=settings, snapshot=kb_mini, reference_month="2025-10")

    return run


def criterion(kind, cid="C", **fields):
    return Criterion(cid, kind, True, fields=fields)


def skill(cid, *concepts):
    return criterion("skill_group", cid, options=[{"concept_id": c} for c in concepts])


@pytest.mark.parametrize(("facts", "status", "level", "span"), [
    (CvFacts(experiences=[Experience(0, "job", Period(None, None),
                                     bullets=[Bullet("E0-b0", concepts=["S0001"])])]), "met", 1.0, "E0-b0"),
    (CvFacts(skill_evidence=[SkillEvidence("S0002", 1.0, "experience", "E0-b1")]), "met", 0.8, "E0-b1"),
    (CvFacts(skill_evidence=[SkillEvidence("S0001", 0.6000000238, "skills")]), "partial", 0.6, None),
    (CvFacts(experiences=[Experience(0, "job", Period(None, None), bullets=[
        Bullet("E0-b2", has_negation=True, concepts=["S0001"])])]), "not_met", 0.0, "E0-b2"),
    (CvFacts(skill_evidence=[SkillEvidence("S0002", 0.6, "skills")]), "partial", 0.6, None),    # chỉ liệt kê kỹ năng con
    (CvFacts(), "unknown", 0.0, None),
])
def test_skill_evidence(assess, facts, status, level, span):
    result = assess(facts, skill("S", "S0001"))["S"]
    assert (result.status, result.value["level"]) == (status, level)
    assert result.evidence == ([{"span_id": span}] if span else [])


def test_and_or(assess):
    facts = CvFacts(
        experiences=[Experience(0, "job", Period(None, None),
                                bullets=[Bullet("E0-b0", has_negation=True, concepts=["S0001"])])],
        skill_evidence=[SkillEvidence("S0008", 0.6, "skills"), SkillEvidence("S0005", 1.0, "project")],
    )
    no, unknown = skill("N", "S0001"), skill("U", "absent", "S0001")
    yes, partial = skill("Y", "S0008", "S0005"), skill("P", "S0008", "absent", "S0001")
    results = assess(facts, no, unknown, yes, partial)
    assert {k: v.status for k, v in results.items()} == {
        "N": "not_met", "U": "unknown", "Y": "met", "P": "partial",
    }
    assert skill_and_status([yes], results) == "met"
    assert skill_and_status([yes, partial], results) == "partial"
    assert skill_and_status([yes, partial, unknown], results) == "unknown"
    assert skill_and_status([yes, partial, unknown, no], results) == "not_met"


def test_experience_uses_month_union_role_weight_and_reference(assess):
    facts = CvFacts(total_exp_months=2, experiences=[
        Experience(0, "job", Period("2025-01", "2025-06"), role_group="Backend"),
        Experience(1, "job", Period("2025-04", "2025-07", True), role_group="Fullstack"),
        Experience(2, "project_personal", Period("2024-01", "2025-09"), role_group="Backend"),
        Experience(3, "job", Period("2024-01", "2024-12"), env_tags=["course"]),
        Experience(4, "intern", Period("2024-12", "2024-12"), role_group="Frontend"),
        Experience(5, "intern", Period("2025-07", None), role_group="Frontend"),
    ])
    total = criterion("experience_total", "XT", min_months=9, max_months=9)
    related = criterion("experience_relevant", "XR", role_groups=["Backend", "Data"], min_months=8)
    results = assess(facts, total, related)
    assert (results["XT"].status, results["XT"].value["months"]) == ("met", 10)
    assert (results["XR"].status, results["XR"].value["months"]) == ("not_met", 7.8)


def test_duration_scopes_spans_to_the_matching_item(assess):
    facts = CvFacts(
        experiences=[
            Experience(0, "job", Period("2025-01", "2025-06"), env_tags=["production"],
                       bullets=[Bullet("E0-b0", concepts=["kafka"])]),
            Experience(1, "project_team", Period("2025-04", "2025-09"),
                       bullets=[Bullet("P0-b0", concepts=["kafka"])]),
            Experience(2, "job", Period("2023-01", "2023-12"), env_tags=["production"],
                       bullets=[Bullet("E1-b0", has_negation=True, concepts=["kafka"])]),
        ],
        skill_evidence=[SkillEvidence("tech-only", 1.0, "experience", last_ym="2025-09")],
    )
    results = assess(facts, criterion("skill_duration", "XS", concept_id="kafka", min_months=9),
                     criterion("context_duration", "XC", env_tag="production", concept_id="kafka", min_months=9),
                     criterion("context_duration", "XC2", env_tag="production", min_months=12),
                     skill("S", "tech-only"),
                     criterion("skill_duration", "XS2", concept_id="tech-only", min_months=1))
    assert (results["XS"].status, results["XS"].value["months"]) == ("met", 9)
    assert results["XS"].evidence == [{"span_id": "E0-b0"}, {"span_id": "P0-b0"}]
    assert (results["XC"].status, results["XC"].value["months"]) == ("not_met", 6)
    assert results["XC2"].value["months"] == 18
    assert results["S"].status == "met"
    assert results["XS2"].value["months"] == 0


@pytest.mark.parametrize(("threshold", "status"), [(6, "met"), (7, "unknown")])
def test_undated_only_changes_status_below_threshold(assess, threshold, status):
    facts = CvFacts(experiences=[
        Experience(0, "job", Period("2025-01", "2025-06")),
        Experience(1, "job", Period("2025-07", None)),
    ])
    result = assess(facts, criterion("experience_total", min_months=threshold))["C"]
    assert result.status == status
    assert result.value == {"months": 6, "threshold": threshold, "has_undated": True}


@pytest.mark.parametrize(("domain", "status"), [
    ("fintech", "met"), ("insurance", "partial"), ("logistics", "unknown"), (None, "unknown"),
])
def test_domain(assess, domain, status):
    facts = CvFacts(experiences=[Experience(0, "job", Period(None, None), domain=domain)])
    assert assess(facts, criterion("domain", domain="fintech"))["C"].status == status


@pytest.mark.parametrize(("edu", "status"), [
    (Education("master", "it"), "met"),
    (Education("bachelor", "other"), "partial"),
    (Education("bachelor", None), "partial"),          # đủ bậc, chưa rõ ngành
    (Education(None, None, major_raw="Tin"), "unknown"),
    (Education("college", "it"), "not_met"),
    (None, "unknown"),
])
def test_education(assess, edu, status):
    facts = CvFacts(education=[edu] if edu else [])
    req = criterion("education", level="bachelor", majors=["it"], equivalent_months=None)
    assert assess(facts, req)["C"].status == status


def test_education_equivalence_uses_jd_role(assess, settings):
    months = settings.rerank.education.equivalent_default_months
    title = criterion("title_level", "T", target_groups=[{"group": "Backend", "conf": 1}])
    req = criterion("education", level="bachelor", majors=["it"], equivalent_months=months)
    facts = CvFacts(education=[Education("college", "it")], experiences=[
        Experience(0, "job", Period("2020-01", "2024-12"), role_group="Fullstack"),
    ])
    results = assess(facts, title, req, criterion("responsibility", "R"))
    assert set(results) == {"C"}
    assert results["C"].status == "met" and results["C"].value["months"] == months
    facts.experiences[0].period = Period("2020-01", None)
    assert assess(facts, title, req)["C"].status == "unknown"
    facts.experiences[0].period = Period("2020-01", "2024-11")
    assert assess(facts, title, req)["C"].status == "not_met"


@pytest.mark.parametrize(("certs", "status"), [
    (["AWS Certified Solutions Architect Associate"], "met"),
    ([{"name": "Azure Associate", "issuer": "Microsoft"}], "met"),
    (["AWS Cloud Practitioner"], "unknown"),          # chung chi khac -> xac minh, khong chan (F10)
    ([], "unknown"),
])
def test_certification(assess, certs, status):
    req = criterion("certification", name="aws solutions architect associate", equivalents=["azure associate"])
    assert assess(CvFacts(certificates=certs), req)["C"].status == status


@pytest.mark.parametrize(("text", "status"), [
    ("IELTS 5.5", "met"), ("TOEIC 550", "partial"), ("IELTS 4.0", "partial"),
    ("TOEIC 225", "not_met"), ("JLPT N2", "unknown"),
])
def test_language_cefr(assess, settings, text, status):
    tests = LanguageTests.from_file(settings.config_dir / "patterns/language_tests.yaml")
    facts = CvFacts(languages=[Language(l.lang, l.cefr, l.text) for l in tests.scores(text)])
    req = criterion("language", lang="en", cefr=4.0)
    assert assess(facts, req)["C"].status == status
