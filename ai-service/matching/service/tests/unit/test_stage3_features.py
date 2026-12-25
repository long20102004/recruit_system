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
from cvmatch.stage3_score_and_rank.step4_job_relevance import job_content_f1, job_relevance
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES, FEATURES_F, FEATURES_L, MONOTONE_F, MONOTONE_L


def criterion(cid, kind, required=True, **fields):
    return Criterion(cid, kind, required, fields=fields)


def title(level=3):
    return criterion("T", "title_level", level=level, target_groups=[{"group": "Backend"}])


@pytest.fixture
def compute(kb_mini):
    settings = load_settings(overrides={"rerank": {"bertscore": {
        "thresholds": {"tau_hi": 0.86, "tau_lo": 0.78}},
        "relevance": {"title_group_weight": 0}}})          # phần nhóm nghề có kiểm thử riêng ở cuối file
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


# Thang dễ tính tay: chức danh 0,6 -> 0 và 0,8 -> 1; nội dung 0,5 -> 0 và 0,9 -> 1
RELEVANCE = {"baseline_f1": 0.6, "full_f1": 0.8, "content_weight": 0.25, "content_baseline_f1": 0.5, "content_full_f1": 0.9}


def _relevance(bert, *, jobs=None, responsibility_ids=("R1", "R2"), **overrides):
    settings = load_settings(overrides={"rerank": {"relevance": {**RELEVANCE, **overrides}}})
    jobs = jobs or [Experience(0, "job", Period("2022-07", None, True), bullets=[Bullet("E0-b0"), Bullet("E0-b1")])]
    return job_relevance(jobs, bert, {"Backend"}, None, settings, responsibility_ids=responsibility_ids)


def _content(f1, title_f1):
    """Một công việc có hai câu, mọi cặp (trách nhiệm, câu) đều có F1 = `f1`."""
    scores = np.full((2, 2), f1)
    return CvScores(["E0-b0", "E0-b1"], scores, scores, job_title_f1={0: title_f1}, crit_ids=["R1", "R2"])


def test_job_content_f1_averages_the_best_responsibility_of_each_bullet():
    recall = np.array([[0.6, 0.2, 0.9, 0.0], [0.3, 0.8, 0.1, 0.0], [1.0, 1.0, 1.0, 1.0]])
    precision = np.array([[0.4, 0.2, 0.9, 0.0], [0.3, 0.8, 0.1, 0.0], [1.0, 1.0, 1.0, 1.0]])
    bert = CvScores(["E0-b0", "E0-b1", "E1-b0", "E2-b0"], recall, precision, crit_ids=["R1", "R2", "G1"])
    jobs = [Experience(0, "job", Period("2022-07", None, True), bullets=[Bullet("E0-b0"), Bullet("E0-b1"), Bullet(None)]),
            Experience(1, "job", Period("2020-01", "2021-01"), bullets=[Bullet("E1-b0"), Bullet("not-scored")]),
            Experience(2, "job", Period("2019-01", "2019-12"), bullets=[Bullet("E2-b0")]),
            Experience(3, "job", Period("2018-01", "2018-12"))]
    out = job_content_f1(jobs, bert, ["R1", "R2"])                    # G1 không phải trách nhiệm -> không tính
    # câu 1: F1(0,6; 0,4) = 0,48; câu 2: 0,8; câu có R = P = 0 -> 0, không chia cho 0; công việc không có câu -> vắng
    assert out == pytest.approx({0: (0.48 + 0.8) / 2, 1: 0.9, 2: 0.0})
    assert job_content_f1(jobs, bert, []) == {} and job_content_f1(jobs, None, ["R1"]) == {}


def test_job_relevance_mixes_title_and_content():
    # chức danh (0,7 - 0,6) / 0,2 = 0,5; nội dung (0,8 - 0,5) / 0,4 = 0,75
    assert _relevance(_content(0.8, 0.7)) == pytest.approx({0: 0.75 * 0.5 + 0.25 * 0.75})
    assert _relevance(_content(0.8, 0.7), content_weight=1) == pytest.approx({0: 0.75})


def test_job_relevance_uses_only_the_title_without_content():
    bert = _content(0.8, 0.7)
    assert _relevance(bert, content_weight=0) == pytest.approx({0: 0.5})
    assert _relevance(bert, responsibility_ids=()) == pytest.approx({0: 0.5})                  # JD không có trách nhiệm
    no_bullets = [Experience(0, "job", Period("2022-07", None, True))]
    assert _relevance(bert, jobs=no_bullets) == pytest.approx({0: 0.5})


def test_job_relevance_is_clamped_and_skips_projects():
    assert _relevance(_content(1.0, 1.0)) == {0: 1.0}
    assert _relevance(_content(0.1, 0.1)) == {0: 0.0}
    # kẹp từng phần trước khi trộn: phần quá cao / quá thấp không lấn hết phần kia
    assert _relevance(_content(0.1, 1.0)) == pytest.approx({0: 0.75})
    assert _relevance(_content(1.0, 0.1)) == pytest.approx({0: 0.25})
    project = [Experience(0, "project_team", Period("2021-01", "2021-06"), bullets=[Bullet("E0-b0")])]
    assert _relevance(_content(1.0, 1.0), jobs=project) == {0: 0.0}


def test_features_use_job_content(compute):
    """Chức danh ở mức "khác nghề" (0) nhưng nội dung công việc ở mức "cùng nghề" (1): số tháng tính theo trọng số nội dung."""
    scale = load_settings().rerank.relevance
    scores = np.full((1, 1), scale.content_full_f1)
    bert = CvScores(["E0-b0"], scores, scores, job_title_f1={0: scale.baseline_f1}, crit_ids=["R1"],
                    best={"R1": {"R": scale.content_full_f1, "span_id": "E0-b0"}})
    v = compute([title(), Criterion("R1", "responsibility", True)], CvFacts(experiences=_jobs()), bert=bert).values
    assert v["relevant_experience"] == pytest.approx(scale.content_weight * 36 / 60)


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


# ------------------------------------------------------- nhóm nghề trong độ liên quan, dự án cho tin fresher


def _grouped(experience, title_f1, *, jd_level=None, bert=True, targets=("Backend",), **overrides):
    values = {**RELEVANCE, "content_weight": 0, "title_group_weight": 0.75, "entry_project_weight": 0.6, **overrides}
    settings = load_settings(overrides={"rerank": {"relevance": values}})
    near = {("Backend", "Backend"): 1.0, ("Backend", "Fullstack"): 0.6}
    scores = CvScores([], np.empty((0, 0)), np.empty((0, 0)), job_title_f1={0: title_f1})
    return job_relevance([experience], scores, set(targets), lambda t, g: near.get((t, g), 0.0), settings,
                         jd_level=jd_level)[0]


@pytest.mark.parametrize(("group", "title_f1", "expected"), [
    ("Backend", 0.6, 0.75),         # cùng nghề, chữ khác hẳn ("Android Developer" / "Lập trình viên Flutter")
    ("Backend", 0.8, 1.0),
    ("Fullstack", 0.7, 0.25 * 0.5 + 0.75 * 0.6),
    ("Design", 0.8, 0.25),          # chữ giống nhưng khác nghề
    (None, 0.7, 0.5),               # không rõ nhóm nghề -> chỉ BERTScore
])
def test_job_title_mixes_bertscore_and_role_group(group, title_f1, expected):
    job = Experience(0, "job", Period("2022-01", "2022-12"), group)
    assert _grouped(job, title_f1) == pytest.approx(expected)
    assert _grouped(job, title_f1, targets=()) == pytest.approx(_grouped(Experience(0, "job", job.period), title_f1))


def test_dated_projects_count_only_for_entry_level_jobs():
    project = Experience(0, "project_personal", Period("2022-01", "2022-12"), "Backend")
    assert _grouped(project, 0.6, jd_level=1) == pytest.approx(0.6)
    assert _grouped(project, 0.6, jd_level=0) == pytest.approx(0.6)
    assert _grouped(project, 0.6, jd_level=3) == _grouped(project, 0.6, jd_level=None) == 0
    undated = Experience(0, "project_personal", Period(None, None), "Backend")
    assert _grouped(undated, 0.6, jd_level=1) == 0


def test_entry_level_job_uses_project_months_for_skill_depth(compute):
    skill = criterion("S1", "skill_group", options=[{"concept_id": "SK_java"}])
    cv = CvFacts(experiences=[Experience(0, "project_personal", Period("2024-01", "2024-12"), "Backend",
                                         bullets=[Bullet("P0-b0", concepts=["SK_java"])])])
    empty = CvScores([], np.empty((0, 0)), np.empty((0, 0)))
    fresher, senior = (compute([title(level), skill], cv, bert=empty).values for level in (1, 4))
    assert fresher["required_skill_depth"] == pytest.approx(12 * 0.6 / 36)
    assert fresher["relevant_experience"] == pytest.approx(12 * 0.6 / 60)
    assert (fresher["months_since_relevant"], senior["months_since_relevant"]) == (6, 120)     # tới 2025-06
    assert senior["required_skill_depth"] == senior["relevant_experience"] == 0


def test_undated_project_is_unknown_not_never_for_entry_level_jobs(compute):
    scale = load_settings().rerank.relevance
    scores = np.full((1, 1), scale.content_full_f1)
    bert = CvScores(["P0-b0"], scores, scores, crit_ids=["R1"], best={"R1": {"R": 0.9, "span_id": "P0-b0"}})
    task = Criterion("R1", "responsibility", True)

    def values(level, period, *more):
        project = Experience(0, "project_personal", period, "Backend", bullets=[Bullet("P0-b0")])
        v = compute([title(level), task], CvFacts(experiences=[project, *more]), bert=bert).values
        return v["relevant_experience"], v["months_since_relevant"]

    undated = Period(None, None)
    assert values(1, undated) == (None, None)
    assert values(4, undated) == (0, 120)                               # tin có kinh nghiệm: dự án không tính
    dated = Experience(1, "project_personal", Period("2024-01", "2024-12"), "Backend")
    assert values(1, undated, dated)[1] == 6                            # có mục ghi ngày thì dùng mục đó
