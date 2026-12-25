import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.work_timeline import Period
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import build_jd_record
from cvmatch.stage3_score_and_rank.criteria import Criterion
from cvmatch.stage3_score_and_rank.step3_criterion_status import status_of_structured_criteria
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Bullet, CvFacts, Education, Experience


@pytest.fixture(scope="module")
def context(kb_mini):
    return CvContext.create(load_settings(), kb_mini, hmac_key="test")


def requirement(context, line, title="Backend Developer"):
    record = build_jd_record({"jd_id": "reader", "title": title, "requirements": [line]}, context)
    heading, row = record.criteria
    assert heading.type == "title_level"
    assert row.required
    return heading, row


def assess(context, heading, row, facts):
    criteria = [Criterion(c.criterion_id, c.type, c.required, fields=c.fields) for c in (heading, row)]
    return status_of_structured_criteria(criteria, facts, settings=context.settings, snapshot=context.snapshot, reference_month="2026-01")[row.criterion_id]


@pytest.mark.parametrize("line", [
    "Tốt nghiệp đại học chuyên ngành Công nghệ thông tin hoặc tương đương.",
    "Bachelor's degree in Computer Science or an equivalent qualification.",
])
@pytest.mark.parametrize(("label", "major", "level", "group", "status"), [
    ("Đại học", "Công nghệ thông tin", "bachelor", "it", "met"),
    ("Bachelor's degree", "Computer Science", "bachelor", "it", "met"),
    ("Cao đẳng", "Khoa học máy tính", "college", "it", "not_met"),
    ("Associate degree", "Software Engineering", "college", "it", "not_met"),
    ("Thạc sĩ", "Khoa học máy tính", "master", "it", "met"),
    ("Master's degree", "Software Engineering", "master", "it", "met"),
    ("Bachelor's degree", "Business Administration", "bachelor", "other", "partial"),
    ("Đại học", "Quản trị kinh doanh", "bachelor", "other", "partial"),
    ("Dai hoc", "Cong nghe thong tin", "bachelor", "it", "met"),
    ("Cử nhân", "Computer Science", "bachelor", "it", "met"),
    ("Ky su", "Software Engineering", "bachelor", "it", "met"),
    ("Cao dang", "Computer Science", "college", "it", "not_met"),
    ("Thac si", "Computer Science", "master", "it", "met"),
    ("Tiến sĩ", "Computer Science", "phd", "it", "met"),
    ("Tien si", "Computer Science", "phd", "it", "met"),
    ("Ph.D.", "Computer Science", "phd", "it", "met"),
    ("Doctor", "Computer Science", "phd", "it", "met"),
])
def test_generated_education(context, line, label, major, level, group, status):
    cv = build_cv_record({"education": [{"level": label, "major": major}]}, context)
    edu, = cv.education
    assert (edu.level, edu.major_group) == (level, group)
    heading, row = requirement(context, line)
    assert row.type == "education"
    assert (row.fields["level"], row.fields["majors"]) == ("bachelor", ["it", "related"])
    for stored_level in (edu.level, label.lower()):
        result = assess(context, heading, row, CvFacts(education=[Education(stored_level, edu.major_group)]))
        assert (result.status, result.value["level"]) == (status, level)


@pytest.mark.parametrize("template", ["Hold the {} certification.", "Có chứng chỉ {}."])
@pytest.mark.parametrize(("title", "certificate", "canonical"), [
    ("Unity Certified Associate: Game Developer", "Unity Certified Associate: Game Developer",
     "unity certified associate game developer"),
    ("AWS Certified Solutions Architect – Associate", "AWS Certified Solutions Architect - Associate",
     "aws solutions architect associate"),
    ("Certified Kubernetes Administrator", "Certified Kubernetes Administrator", "certified kubernetes administrator"),
    ("ISTQB Certified Tester Foundation Level", "ISTQB Certified Tester Foundation Level",
     "istqb certified tester foundation level"),
    ("Google Cloud Professional Machine Learning Engineer", "Google Cloud Professional Machine Learning Engineer",
     "google cloud professional machine learning engineer"),
    ("Microsoft Power BI Data Analyst Associate", "Microsoft Power BI Data Analyst Associate",
     "microsoft power bi data analyst associate"),
    ("Oracle Certified Professional, Java SE", "Oracle Certified Professional Java SE",
     "oracle certified professional java se"),
    ("PMP", "PMP certification", "pmp"),
    ("CompTIA Security+", "CompTIA Security+", "comptia security+"),
    ("ITIL 4 Foundation", "ITIL 4 Foundation chứng chỉ", "itil 4 foundation"),
    ("Tableau Certified Data Analyst", "Tableau Certified Data Analyst", "tableau certified data analyst"),
    ("TOGAF Enterprise Architecture Practitioner", "TOGAF Enterprise Architecture Practitioner",
     "togaf enterprise architecture practitioner"),
])
def test_generated_certificate(context, template, title, certificate, canonical):
    heading, row = requirement(context, template.format(title))
    assert row.type == "certification"
    assert row.fields["name"] == canonical
    result = assess(context, heading, row, CvFacts(certificates=[certificate.lower()]))
    assert (result.status, result.value["matched"]) == ("met", [canonical])


@pytest.mark.parametrize(("line", "role_title", "group", "months"), [
    ("Tối thiểu 4,5 năm kinh nghiệm ở vai trò Kỹ sư Firmware IoT Công nghiệp.",
     "Kỹ sư Firmware IoT Công nghiệp", "Embedded", 54),
    ("Tối thiểu 2 năm kinh nghiệm ở vai trò Kỹ sư Backend Junior.", "Kỹ sư Backend Junior", "Backend", 24),
    ("At least 4.5 years of experience in a Senior Data Engineer role.", "Senior Data Engineer", "Data", 54),
])
def test_generated_role_years(context, line, role_title, group, months):
    heading, row = requirement(context, line, title="QA Engineer")
    target, _ = requirement(context, line, title=role_title)
    assert row.type == "experience_relevant"
    assert row.fields == {"min_months": months, "max_months": None, "role_groups": [group], "title": role_title}
    assert row.fields["role_groups"] == [g["group"] for g in target.fields["target_groups"]]
    assert heading.fields["target_groups"][0]["group"] == "QA"
    facts = CvFacts(experiences=[Experience(0, "job", Period("2020-01", "2024-06"), role_group=group)])
    result = assess(context, heading, row, facts)
    assert (result.status, result.value["months"]) == ("met", 54)


def test_unclassified_role_years(context):
    heading, row = requirement(context, "At least 2 years of experience in a Steward role.")
    assert row.type == "experience_relevant"
    assert row.fields["role_groups"] == []
    assert assess(context, heading, row, CvFacts()).status == "unknown"


@pytest.mark.parametrize(("line", "lo", "hi"), [
    ("Có từ 8 tháng đến 2 năm kinh nghiệm", 8, 24),
    ("1-2 năm", 12, 24),
    ("2–3 years", 24, 36),
    ("from 6 months to 1 year", 6, 12),
])
def test_duration_range(context, line, lo, hi):
    record = build_jd_record({"jd_id": "range", "title": "Backend Developer", "requirements": [line]}, context)
    heading, row = record.criteria
    assert row.type == "experience_total"
    assert row.fields == {"min_months": lo, "max_months": hi}
    assert (record.meta.min_years, record.meta.max_years) == (lo / 12, hi / 12)
    assert assess(context, heading, row, CvFacts()).value["threshold"] == lo


def test_months_without_experience_cue(context):
    _, row = requirement(context, "Available to start in 2 months.")
    assert row.type == "responsibility"

def test_gate_education_with_equivalent_only_verifies():
    from types import SimpleNamespace

    from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus, gated

    gate = SimpleNamespace(hard_types=["education", "language"], duration_tolerance_months=12)
    eq = Criterion("E1", "education", True, fields={"level": "bachelor", "equivalent_months": 36})
    strict = Criterion("E2", "education", True, fields={"level": "bachelor", "equivalent_months": None})
    st = {"E1": CriterionStatus("E1", "not_met", {"months": 0, "threshold": 36}),
          "E2": CriterionStatus("E2", "not_met", {})}
    assert gated([eq], st, gate) == (False, ["E1"])
    assert gated([strict], st, gate) == (True, [])
    crit = Criterion("E3", "education", True, critical=True, fields={"equivalent_months": 36})
    assert gated([crit], {"E3": CriterionStatus("E3", "not_met", {})}, gate)[0] is True


# R-real (2026-12-13): dong so nam trong JD that
def _job(idx, start, end, *concepts, role="Backend"):
    return Experience(idx, "job", Period(start, end), role_group=role,
                      bullets=[Bullet(f"E{idx}-b1", concepts=list(concepts))])


def test_years_with_or_is_one_criterion(context):
    heading, row = requirement(context, "3+ years of experience in Kubernetes or Docker.", title="DevOps Engineer")
    assert row.type == "skill_duration"
    assert set(row.fields["any_of"]) == {"S0019", "S0020"}
    record = build_jd_record({"jd_id": "or", "title": "DevOps Engineer",
                           "requirements": ["3+ years of experience in Kubernetes or Docker."]}, context)
    assert sum(c.type == "skill_duration" for c in record.criteria) == 1
    facts = CvFacts(experiences=[_job(0, "2021-01", "2024-12", "S0019")])
    assert assess(context, heading, row, facts).status == "met"


def test_skill_years_count_child_concept(context):
    heading, row = requirement(context, "Tối thiểu 2 năm kinh nghiệm .NET.", title=".NET Developer")
    assert (row.type, row.fields["concept_id"]) == ("skill_duration", "S0017")
    facts = CvFacts(experiences=[_job(0, "2022-01", "2024-12", "S0018")])     # ASP.NET Core
    result = assess(context, heading, row, facts)
    assert (result.status, result.value["months"]) == ("met", 36)


def test_work_years_with_suffix_is_total(context):
    _, row = requirement(context, "Có từ 2 năm kinh nghiệm làm việc trở lên.")
    assert (row.type, row.fields) == ("experience_total", {"min_months": 24, "max_months": None})


@pytest.mark.parametrize("line", [
    "Không yêu cầu kinh nghiệm (có kinh nghiệm dưới 1 năm là 1 lợi thế)",
    "No prior experience required.",
])
def test_no_experience_required(context, line):
    record = build_jd_record({"jd_id": "none", "title": "QA Intern", "requirements": [line]}, context)
    assert [c.type for c in record.criteria] == ["title_level"]


def test_upper_bound_years_is_not_minimum(context):
    record = build_jd_record({"jd_id": "upper", "title": "Backend Developer",
                           "requirements": ["Ứng viên có kinh nghiệm dưới 1,5 năm cần có đồ án tốt."]}, context)
    assert not any(c.type.endswith("_duration") or c.type.startswith("experience") for c in record.criteria)


def test_discipline_years_are_role_years(context):
    _, row = requirement(context, "Tối thiểu 2 năm kinh nghiệm microservices.", title="Backend Developer")
    assert (row.type, row.fields["role_groups"], row.fields["min_months"]) == ("experience_relevant", ["Backend"], 24)


def test_tool_years_stay_skill_years(context):
    _, row = requirement(context, "Tối thiểu 2 năm kinh nghiệm làm việc với REST API.")
    assert (row.type, row.fields["concept_id"]) == ("skill_duration", "S0024")


def test_equivalent_position_uses_jd_title_groups(context):
    """'o vi tri tuong duong' / 'in a similar role' tro ve chuc danh JD -> role_groups = nhom nghe cua chuc danh."""
    for line in ("Tối thiểu 4 năm kinh nghiệm ở vị trí tương đương",
                 "At least 4 years of experience in a similar role"):
        heading, row = requirement(context, line, title="Senior Backend Developer")
        assert row.type == "experience_relevant"
        assert row.fields["role_groups"] == [g["group"] for g in heading.fields["target_groups"]] != []
