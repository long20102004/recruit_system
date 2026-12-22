"""Vi du cho tung nhom feature rerank v2."""

import numpy as np
import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness, SkillRelations
from cvmatch.shared.work_timeline import Period
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus
from cvmatch.stage3_score_and_rank.step2_bertscore import CvScores
from cvmatch.stage3_score_and_rank.step3_criterion_status import status_of_structured_criteria
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Bullet, CvFacts, Education, Experience, Language, SkillEvidence
from cvmatch.stage3_score_and_rank.step4_features import compute_features
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES, FEATURES_F, FEATURES_L, MONOTONE_F, MONOTONE_L


def criterion(cid, kind, required=True, **fields):
    return Criterion(cid, kind, required, fields=fields)


def title(level=3):
    return criterion("T", "title_level", level=level, target_groups=[{"group": "Backend"}])


@pytest.fixture
def compute(kb_mini):
    settings = load_settings(overrides={"rerank": {"bertscore": {
        "thresholds": {"tau_hi": 0.86, "tau_lo": 0.78}}}})
    roles = RoleGroupRelatedness.from_config(kb_mini, settings.retrieve.role)
    skills = SkillRelations(kb_mini)

    def run(criteria, facts, *, bert=None, overrides=None, **features):
        statuses = status_of_structured_criteria(criteria, facts, settings=settings, snapshot=kb_mini, reference_month="2025-07")
        statuses.update(overrides or {})
        return compute_features(criteria, facts, bert, statuses, "2025-07", settings=settings, role_rel=roles,
                       skill_rel=skills, **features)
    return run


def test_schema():
    assert FEATURES_F == ("title_match", "responsibility_coverage", "responsibility_in_role", "criteria_coverage", "document_similarity", "relevant_experience", "months_since_relevant", "level_fit", "core_tech_evidence", "required_skill_coverage", "required_skill_depth", "preferred_skill_coverage")
    assert FEATURES_L == ("level_fit", "core_tech_evidence", "required_skill_coverage", "required_skill_depth", "preferred_skill_coverage", "relevant_experience_kb", "months_since_relevant_kb", "document_similarity")
    assert {"A4", "B2", "B3", "B4", "D2", "A3", "G4", "C1", "I1", "I2", "I3", "I4"}.isdisjoint(ALL_FEATURES)
    assert {f: d for f, d in zip(FEATURES_F, MONOTONE_F) if d != 1} == {"months_since_relevant": -1}
    assert {f: d for f, d in zip(FEATURES_L, MONOTONE_L) if d != 1} == {"months_since_relevant_kb": -1}


def _jobs():
    return [Experience(0, "job", Period("2022-07", None, True), "Backend", bullets=[Bullet("E0-b0")]),
            Experience(1, "project_team", Period("2021-01", "2021-06"), bullets=[Bullet("P0-b0")])]


def test_bertscore_features_and_role(compute):
    settings = load_settings()
    full = settings.rerank.relevance.full_f1
    criteria = [Criterion("R1", "responsibility", True), Criterion("R2", "responsibility", True),
                Criterion("R3", "responsibility", False), criterion("S1", "skill_group", options=[]),
                criterion("G1", "domain", domain="fintech"), title()]
    best = {"R1": {"R": 0.9, "span_id": "E0-b0"}, "R2": {"R": 0.7, "span_id": "P0-b0"},
            "R3": {"R": 0.95, "span_id": "X"}, "S1": {"R": 0.8, "span_id": "E0-b0"},
            "G1": {"R": 0.6, "span_id": "E0-b0"}}
    bert = CvScores([], np.empty((0, 0)), np.empty((0, 0)), title_f1=0.92, best=best, job_title_f1={0: full})
    v = compute(criteria, CvFacts(experiences=_jobs()), bert=bert).values
    assert v["responsibility_coverage"] == pytest.approx((0.9 + 0.7 + 0.5 * 0.95) / 2.5)
    # cau bang chung o cong viec dung nghe (rel 1) / du an (0,6) / khong thuoc muc nao (0,5)
    assert v["responsibility_in_role"] == pytest.approx((0.9 * 1 + 0.7 * 0.6 + 0.5 * 0.95 * 0.5) / 2.5)
    assert v["criteria_coverage"] == pytest.approx((0.9 + 0.7 + 0.95 + 0.8 + 0.6) / 5)
    assert (v["domain_match"], v["title_match"]) == pytest.approx((0.6, 0.92))
    bert.job_title_f1 = {0: settings.rerank.relevance.baseline_f1}        # chuc danh khac nghe -> rel 0
    assert compute(criteria, CvFacts(experiences=_jobs()), bert=bert).values["responsibility_in_role"] == pytest.approx(
        (0.7 * 0.6 + 0.5 * 0.95 * 0.5) / 2.5)
    del best["R2"]
    row = compute(criteria, CvFacts(experiences=_jobs()), bert=bert)
    assert row.values["responsibility_coverage"] is None and row.missing_reason["responsibility_coverage"] == "insufficient"


def test_relevant_months_and_recency(compute):
    settings = load_settings()
    cv = CvFacts(experiences=_jobs())
    bert = CvScores([], np.empty((0, 0)), np.empty((0, 0)), job_title_f1={0: settings.rerank.relevance.full_f1})
    v = compute([title()], cv, bert=bert).values
    assert v["months_since_relevant"] == 0 and v["relevant_experience"] == pytest.approx(36 / 60)       # 2022-07 .. 2025-06, du an khong tinh
    assert v["months_since_relevant_kb"] == 0 and v["relevant_experience_kb"] == pytest.approx(36 / 60)      # nhom nghe Backend = dich
    bert.job_title_f1 = {0: settings.rerank.relevance.baseline_f1}
    v = compute([title()], cv, bert=bert).values
    assert (v["relevant_experience"], v["months_since_relevant"]) == (0, 120)
    cv.experiences[0].period = Period("2020-01", "2024-12")
    assert compute([title()], cv).values["months_since_relevant_kb"] == 6
    row = compute([title()], cv, bert_error=True)                    # Model L: khong co BERTScore
    assert row.values["relevant_experience"] is None and row.missing_reason["relevant_experience"] == "error"
    assert row.values["relevant_experience_kb"] == 1


def test_skill_levels_core_and_depth(compute):
    ev = [SkillEvidence("S0001", 1.0, "experience"), SkillEvidence("S0021", 1.0, "project"),
          SkillEvidence("S0030", 0.6, "skills")]
    criteria = [Criterion("S1", "skill_group", True, fields={"options": [{"concept_id": "S0001"}]},
                          object_concepts=["S0001"]),
                Criterion("S2", "skill_group", True, fields={"options": [{"concept_id": "S0021"}]},
                          object_concepts=["S0021"]),
                Criterion("S3", "skill_group", True, fields={"options": [{"concept_id": "S0030"}]},
                          object_concepts=["S0030"]),
                Criterion("P1", "skill_group", False, fields={"options": [{"raw_term": "docker"}]}),
                Criterion("T", "title_level", True, text_raw="Kafka Engineer", object_concepts=["S0021"],
                          fields={"level": 3, "target_groups": [{"group": "Backend"}]})]
    cv = CvFacts(skill_evidence=ev, raw_skill_levels={"docker": 0.6}, experiences=[
        Experience(0, "job", Period("2023-01", "2025-06"), "Backend", bullets=[Bullet("E0-b0", concepts=["S0001"])]),
        Experience(1, "job", Period("2018-01", "2018-12"), "Backend", bullets=[Bullet("E1-b0", concepts=["S0001"])])])
    v = compute(criteria, cv).values
    assert v["required_skill_coverage"] == pytest.approx((1.0 + 0.8 + 0.5) / 3)
    assert v["preferred_skill_coverage"] == 0.5
    assert v["core_tech_evidence"] == 0.8                                            # Kafka: trong chuc danh -> chu dao, o du an
    # S0001: 30 thang gan day + 12 thang cu x 0,5 = 36 -> 1; S0021, S0030 khong dung trong cong viec -> 0
    assert v["required_skill_depth"] == pytest.approx((1.0 + 0 + 0) / 3)
    criteria[-1] = title()                                           # khong concept nao noi bat -> hoa -> NaN
    row = compute(criteria, cv)
    assert row.values["core_tech_evidence"] is None and row.missing_reason["core_tech_evidence"] == "not_applicable"


def test_jd_level_inference(compute):
    cv = CvFacts(experiences=[Experience(0, "job", Period("2022-07", None, True), "Backend")])
    assert compute([title(4)], cv).values["level_fit"] == 0.75
    assert compute([title(2)], cv).values["level_fit"] == 0.875
    no_level = Criterion("T", "title_level", True, text_raw="Backend Developer",
                         fields={"level": None, "target_groups": [{"group": "Backend"}]})
    row = compute([no_level], cv)
    assert row.values["level_fit"] is None and row.missing_reason["level_fit"] == "not_applicable"
    years = criterion("XR", "experience_relevant", role_groups=["Backend"], min_months=36)
    assert compute([no_level, years], cv).values["level_fit"] == 1.0         # 3 nam -> cap 3 = cap CV
    intern = Criterion("T", "title_level", True, text_raw="Thực tập sinh Backend",
                       fields={"level": None, "target_groups": [{"group": "Backend"}]})
    assert compute([intern], cv).values["level_fit"] == pytest.approx(1 - 0.5 * 2 / 4)   # CV cap 3, JD cap 1
    internal = Criterion("T", "title_level", True, text_raw="Internal Tools Engineer",
                         fields={"level": None, "target_groups": [{"group": "Backend"}]})
    assert compute([internal], cv).values["level_fit"] is None               # "internal" khong phai "intern"


def test_profile_and_missing_reasons(compute):
    criteria = [title(), Criterion("R", "responsibility", True),
                criterion("G", "domain", domain="fintech"),
                criterion("E", "education", level="bachelor", majors=["it"]),
                criterion("L", "language", lang="en", cefr=4)]
    cv = CvFacts(experiences=[Experience(0, "job", Period(None, None), "Backend", domain="fintech")],
                 education=[Education("bachelor", "other")], languages=[Language("en", 3)])
    row = compute(criteria, cv, bert_error=True)
    assert tuple(row.values) == ALL_FEATURES
    assert {row.missing_reason[f] for f in ("responsibility_coverage", "responsibility_in_role", "criteria_coverage", "domain_match", "title_match", "relevant_experience", "months_since_relevant")} == {"error"}
    assert row.missing_reason["document_similarity"] == "insufficient" and row.missing_reason["relevant_experience_kb"] == "insufficient"
    assert row.missing_reason["required_skill_coverage"] == "not_applicable"
    assert all((v is None) == (f in row.missing_reason) for f, v in row.values.items())
