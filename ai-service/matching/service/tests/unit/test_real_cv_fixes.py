"""Các lỗi tìm thấy khi chạy CV thật với JD nhập từ form (plan K, vòng 2). Không DB, không GPU."""

from pathlib import Path

import pytest

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.settings import load_settings
from cvmatch.shared.text_tools.education_and_languages import lowest_degree_level
from cvmatch.shared.text_tools.normalize import parse_ym
from cvmatch.shared.work_timeline import Period
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import build_jd_record
from cvmatch.stage3_score_and_rank.criteria import Criterion, gate_detail
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Bullet, CvFacts, Experience, Language, SkillEvidence
from cvmatch.stage3_score_and_rank.step3_criterion_status import status_of_structured_criteria
from cvmatch.stage3_score_and_rank.step5_ranker_model import Contributions
from cvmatch.stage4_explain.reasons import build_reasons

KB = Path(__file__).resolve().parents[3] / "kb-builder" / "out" / "snapshot" / "kb-2026-11-24"


@pytest.fixture(scope="module")
def context():
    if not (KB / "manifest.json").exists():
        pytest.skip(f"khong co snapshot {KB}")
    return CvContext.create(load_settings(), KBSnapshot.from_dir(KB), hmac_key="k", ingest_ym="2026-12")


@pytest.fixture(scope="module")
def ids(context):
    return {name: context.matcher.alias_to_skill[name] for name in ("react", "vue.js", "angular", "mysql", "english")}


def jd(context, **fields):
    return build_jd_record({"jd_id": "j", "title": "Frontend Developer", "skills": [{"name": "React"}], **fields},
                           context)


def of_type(record, kind):
    return [c for c in record.criteria if c.type == kind]


def assess(context, facts, *criteria):
    return status_of_structured_criteria(list(criteria), facts, settings=context.settings, snapshot=context.snapshot,
                                         reference_month="2026-12")


# ------------------------------------------------------------------ đọc JD


@pytest.mark.parametrize(("text", "level"), [
    ("Tốt nghiệp Đại học/cao đẳng chuyên ngành CNTT", "college"),
    ("Tốt nghiệp Cao đẳng trở lên", "college"),
    ("Tốt nghiệp Đại học, ưu tiên Thạc sĩ", "bachelor"),
    ("Tốt nghiệp đại học", "bachelor"),
    ("Bachelor's degree from an accredited college", "bachelor"),
    ("Biết Java", None),
])
def test_jd_accepts_the_lowest_degree_it_mentions(text, level):
    assert lowest_degree_level(text) == level


def test_interchangeable_frameworks_are_one_duration(context, ids):
    record = jd(context, requirements=["Tối thiểu 1 - 3 năm kinh nghiệm sử dụng ReactJS, VueJS, Angular."])
    (duration,) = of_type(record, "skill_duration")
    assert set(duration.fields["any_of"]) == {ids["react"], ids["vue.js"], ids["angular"]}


@pytest.mark.parametrize("line", ["3 năm kinh nghiệm Java, Spring Boot", "3 năm kinh nghiệm MySQL và PostgreSQL"])
def test_tools_used_together_stay_separate(context, line):
    durations = of_type(jd(context, requirements=[line]), "skill_duration")
    assert len(durations) == 2 and not any(c.fields.get("any_of") for c in durations)


def test_form_min_years_becomes_a_criterion(context):
    (c,) = of_type(jd(context, min_years=3.0, requirements=["Biết Git"]), "experience_relevant")
    assert (c.fields["min_months"], c.fields["role_groups"], c.required) == (36, ["Frontend"], True)
    assert c.text_raw == "Kinh nghiệm tối thiểu 3 năm đúng nghề"


def test_form_min_years_is_not_counted_twice(context):
    record = jd(context, min_years=3.0, requirements=["Ít nhất 3 năm kinh nghiệm React"])
    assert len(of_type(record, "skill_duration")) == 1
    assert not of_type(record, "experience_relevant") and not of_type(record, "experience_total")


@pytest.mark.parametrize(("level", "rank"), [
    ("Intern", 0), ("Fresher", 1), ("Junior", 2), ("Middle", 3), ("Senior", 4), ("Lead", 5), ("Manager", 5)])
def test_every_form_level_is_understood(context, level, rank):
    assert jd(context, level=level).meta.level_rank == rank


# ------------------------------------------------------------------ đọc CV


@pytest.mark.parametrize("text", ["Thg 5 2024", "thg 5/2024", "Thg. 05, 2024"])
def test_thg_month(text):
    assert parse_ym(text) == "2024-05"


@pytest.mark.parametrize(("title", "level"), [
    ("Thực tập sinh Frontend & Backend - LEADER", 0),
    ("SEO Intern, SEO Executive & SEO Leader", 5),
    ("Senior/Lead Developer", 5),
    ("Team Leader", 5),
])
def test_intern_team_leader_is_still_an_intern(context, title, level):
    assert context.lookup.split_title(title)[0] == level


def test_pixel_perfect_is_not_prefect(context):
    assert context.matcher.find("led the perfect pixel conversion project") == []
    assert context.matcher.find("prefect and airflow pipelines")


def test_cv_languages_and_project_tech_are_kept(context, ids):
    record = build_cv_record({
        "personal_info": {"email": "a@x.test"},
        "languages": [{"language": "Tiếng Anh", "note": "giao tiếp cơ bản"}],
        "personal_projects": [{"name": "Shop", "start_date": "01/2023", "end_date": "12/2023", "tech_stack": ["ReactJS"],
                               "description": ["Trang bán hàng"]}],
    }, context)
    evidence = {e.concept_id: e.level for e in record.skill_evidence}
    assert evidence[ids["english"]] == pytest.approx(0.6)
    assert context.matcher.alias_to_skill["communication"] not in evidence
    assert record.experiences[0].tech_concepts == [ids["react"]]


# ------------------------------------------------------------------ trạng thái tiêu chí


def react_years(ids, months=36):
    return Criterion("XS01", "skill_duration", True, text_raw="3 năm React",
                     fields={"concept_id": ids["react"], "raw_term": None, "min_months": months})


def test_project_tech_counts_towards_duration(context, ids):
    facts = CvFacts(experiences=[Experience(0, "project_personal", Period("2023-01", "2023-12"),
                                            tech_concepts=[ids["react"]])])
    result = assess(context, facts, react_years(ids, 12))["XS01"]
    assert (result.status, result.value["months"]) == ("met", 12)


@pytest.mark.parametrize("facts_of", [
    lambda react: CvFacts(skill_evidence=[SkillEvidence(react, 0.6, "skills")]),
    lambda react: CvFacts(experiences=[Experience(0, "project_personal", Period(None, None), tech_concepts=[react])],
                          skill_evidence=[SkillEvidence(react, 1.0, "project")]),
])
def test_known_skill_without_dates_is_unknown_and_never_blocks(context, ids, facts_of):
    c = react_years(ids)
    statuses = assess(context, facts_of(ids["react"]), c)
    assert statuses["XS01"].status == "unknown"
    assert gate_detail([c], statuses, context.settings.rerank.gate) == ([], ["XS01"])


def test_absent_or_short_skill_is_still_not_met(context, ids):
    short = CvFacts(experiences=[Experience(0, "job", Period("2024-01", "2024-06"),
                                            bullets=[Bullet("E0-b0", concepts=[ids["react"]])])],
                    skill_evidence=[SkillEvidence(ids["react"], 1.0, "experience", "E0-b0")])
    for facts in (CvFacts(), short):
        c = react_years(ids)
        statuses = assess(context, facts, c)
        assert statuses["XS01"].status == "not_met"
        assert gate_detail([c], statuses, context.settings.rerank.gate)[0] == ["XS01"]


def test_language_test_proves_the_language_skill(context, ids):
    english = Criterion("S01", "skill_group", True, text_raw="Tiếng Anh",
                        fields={"options": [{"concept_id": ids["english"]}]})
    react = Criterion("S02", "skill_group", True, text_raw="React", fields={"options": [{"concept_id": ids["react"]}]})
    result = assess(context, CvFacts(languages=[Language("en", 3.8, "TOEIC 695")]), english, react)
    assert result["S01"].status == "met" and result["S01"].value["text"] == "TOEIC 695"
    assert result["S02"].status == "unknown"
    assert assess(context, CvFacts(languages=[Language("ja", 2.0, "JLPT N4")]), english)["S01"].status == "unknown"


# ------------------------------------------------------------------ giải thích


def row(kind, text, status, *, required=True, **value):
    return {"type": kind, "text": text, "status": status, "required": required, "value": value}


def test_reasons_use_numbers_and_names_of_this_cv():
    rows = [row("experience_relevant", "1 năm", "met", threshold=12), row("skill_group", "React", "met"),
            row("skill_group", "Redux", "unknown"), row("responsibility", "Viết giao diện", "met")]
    out = build_reasons(Contributions(("relevant_experience", "relevant_experience_kb", "responsibility_coverage"),
                                      ("months_since_relevant", "required_skill_coverage")),
                        {"relevant_experience": 52 / 60, "relevant_experience_kb": 52 / 60, "months_since_relevant": 47,
                         "responsibility_coverage": 0.8, "required_skill_coverage": 0.3}, rows)
    assert [r["text"] for r in out["pos"]] == ["Đã làm công việc đúng nghề khoảng 52 tháng (tin cần 12 tháng)",
                                              "CV có nội dung gần với 1/1 trách nhiệm của tin"]
    assert out["neg"] == [{"text": "Lần gần nhất làm đúng nghề cách đây 47 tháng", "items": []},
                          {"text": "Chưa thấy trong CV các kỹ năng bắt buộc", "items": ["Redux"]}]


def test_reasons_never_contradict_the_facts():
    out = build_reasons(Contributions(("relevant_experience", "required_skill_coverage"),
                                      ("months_since_relevant", "level_fit", "relevant_experience")),
                        {"relevant_experience": 0.0, "required_skill_coverage": 0.0, "months_since_relevant": 0,
                         "level_fit": 1.0}, [row("skill_group", "React", "unknown")])
    assert out == {"pos": [], "neg": [{"text": "Chưa thấy công việc đúng nghề trong CV", "items": []}]}
