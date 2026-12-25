"""Lỗi chấm điểm tìm thấy ở vòng 10 (rà mã + CV thật): ngày tháng, "không rõ" thừa, cấp bậc, ngoại ngữ. Không DB, không GPU."""

import pytest

from test_real_cv_fixes import assess, context, ids  # noqa: F401 - fixture dùng lại
from test_stage3_features import compute, title  # noqa: F401
from cvmatch.shared.settings import load_settings
from cvmatch.shared.months import month_span
from cvmatch.shared.work_timeline import Period, union_months
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus, gate_detail
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import CvFacts, Education, Experience, Language

MONTH = "2026-12"


# fixture `compute` lấy tháng tham chiếu 2025-07
def _row(compute, criteria, *jobs):  # noqa: F811
    return compute(criteria, CvFacts(experiences=list(jobs))).values


def _job(idx, group, start, end, *, current=False, name="Backend Developer", tech=()):
    return Experience(idx, "job", Period(start, end, current), group, title_raw=name, tech_concepts=list(tech))


def test_job_started_this_month_is_dated_with_zero_months():
    assert len(month_span(MONTH, MONTH, is_current=True)) == 0
    assert union_months([Period(MONTH, None, True)], MONTH) == (0, True)
    assert month_span("2027-03", MONTH, is_current=True) is None          # bắt đầu trong tương lai: vẫn là ngày sai
    assert month_span(None, MONTH, is_current=True) is None


def test_contract_ending_in_the_future_counts_as_current(compute):  # noqa: F811
    assert _row(compute, [title()], _job(0, "Backend", "2023-12", "2026-01"))["months_since_relevant"] == 0
    assert _row(compute, [title()], _job(0, "Backend", "2025-09", "2026-01"))["months_since_relevant"] == 120   # chưa vào làm


def test_undated_job_in_another_field_does_not_hide_known_months(compute):  # noqa: F811
    dated = _job(0, "Backend", "2023-01", "2024-12")
    other = _job(1, "Business", None, None, name="Sales")
    assert _row(compute, [title()], dated, other)["relevant_experience"] == pytest.approx(24 / 60)
    assert _row(compute, [title()], dated, _job(1, "Backend", None, None))["relevant_experience"] is None   # đúng nghề


def test_cv_without_any_description_has_no_unknown_experience(compute):  # noqa: F811
    row = _row(compute, [title()])
    assert (row["relevant_experience"], row["months_since_relevant"]) == (0.0, 120)


def test_preferred_years_do_not_lower_the_job_level(compute):  # noqa: F811
    def years(cid, months, required):
        return Criterion(cid, "experience_relevant", required, fields={"min_months": months, "role_groups": ["Backend"]})

    job = _job(0, "Backend", "2020-01", "2025-06")
    row = _row(compute, [title(None), years("XR01", 60, True), years("XR02", 12, False)], job)
    assert row["level_fit"] == 1.0


def test_declared_tech_stack_counts_for_skill_depth(context, ids):  # noqa: F811
    from cvmatch.shared.knowledge_base.relatedness import SkillRelations
    from cvmatch.stage3_score_and_rank.step4_features import _skill_depth

    need = Criterion("S01", "skill_group", True, fields={"options": [{"concept_id": ids["react"]}]})
    cv = CvFacts(experiences=[_job(0, "Frontend", "2023-12", "2026-11", tech=[ids["react"]])])
    assert _skill_depth(need, cv, SkillRelations(context.snapshot), MONTH, 36) == 1.0


def test_years_in_a_named_other_title_use_that_title(context):  # noqa: F811
    jd_title = Criterion("T", "title_level", True, text_raw="Business Analyst",
                         fields={"target_groups": [{"group": "Business"}], "level": 3})
    need = Criterion("XR01", "experience_relevant", True, text_raw="3 năm ở vị trí Project Manager",
                     fields={"min_months": 36, "role_groups": ["Business"], "title": "Project Manager"})

    def status(name):
        return assess(context, CvFacts(experiences=[_job(0, "Business", "2023-01", "2025-12", name=name)]),
                      jd_title, need)["XR01"].status

    assert status("Project Manager") == "met"
    assert status("Business Analyst") == "not_met"


def test_school_implies_bachelor_even_without_level_and_major(context):  # noqa: F811
    need = Criterion("E01", "education", True, fields={"level": "bachelor", "majors": ["any"]})
    cv = CvFacts(education=[Education(None, None, "graduated", ["ptit"]), Education("college", "it", "graduated", [])])
    assert assess(context, cv, need)["E01"].status == "met"


def test_one_of_two_languages_is_enough(context):  # noqa: F811
    rows = [Criterion("L01", "language", True, fields={"lang": "en", "cefr": 5.0, "alt_group": "requirements:0:0"}),
            Criterion("L02", "language", True, fields={"lang": "ja", "cefr": 3.0, "alt_group": "requirements:0:0"})]
    cv = CvFacts(languages=[Language("en", 2.0, "TOEIC 225"), Language("ja", 3.0, "JLPT N3")])
    assert {k: v.status for k, v in assess(context, cv, *rows).items()} == {"L01": "met", "L02": "met"}
    for row in rows:
        del row.fields["alt_group"]
    assert assess(context, cv, *rows)["L01"].status == "not_met"           # hai yêu cầu riêng: xét riêng


@pytest.mark.parametrize(("text", "names"), [
    ("vận hành luồng ETL và hệ thống SIEM", {"ETL", "SIEM"}),
    ("cấu hình VPN, viết tài liệu SRS", {"VPN", "Requirements Documentation"}),
    ("lập trình C/C++ cho thiết bị", {"C", "C++"}),
    ("a safe port for man and test", set()),              # từ thường, đã đánh dấu dễ nhầm trong KB
])
def test_short_names_in_sentences(context, text, names):  # noqa: F811
    from cvmatch.shared.text_tools.normalize import normalize

    assert {context.snapshot.skills[i].name for i in context.matcher.find_ids(normalize(text))} == names


def test_platform_does_not_prove_a_language(context):  # noqa: F811
    from cvmatch.shared.knowledge_base.relatedness import SkillRelations

    rel, find = SkillRelations(context.snapshot), context.matcher.alias_to_skill.get
    assert rel.relation(find("kotlin"), find("android")) != "parent" and rel.relation(find("swift"), find("ios")) != "parent"
    assert rel.relation(find("c"), find("c/c++")) == "parent"          # C/C++ là biết cả C


def test_month_tolerance_does_not_apply_to_languages():
    gate = load_settings().rerank.gate
    need = Criterion("L01", "language", True, fields={"lang": "en", "cefr": 5.0})
    low = CriterionStatus("L01", "not_met", {"cefr": 2.0, "threshold": 5.0})
    assert gate_detail([need], {"L01": low}, gate) == (["L01"], [])


def test_long_career_in_a_loosely_related_job_is_not_relevant_experience():
    from cvmatch.shared.work_timeline import weighted_months

    def value(*jobs):          # (bắt đầu, kết thúc, mức đúng nghề)
        return weighted_months(jobs, lambda j: Period(j[0], j[1]), lambda j: j[2], reference_month=MONTH).best_months(60)

    assert value(("2010-01", "2024-12", 0.3)) == pytest.approx(18)          # 180 tháng gần nghề 0,3: không thành 54
    assert value(("2023-01", "2024-12", 1.0)) == 24                          # đúng nghề: vẫn đủ từng tháng
    assert value(("2015-01", "2019-12", 0.3), ("2020-01", "2024-12", 1.0)) == 60
