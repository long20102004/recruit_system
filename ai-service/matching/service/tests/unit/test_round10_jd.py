"""Các trường hợp tách tiêu chí JD, dùng snapshot cục bộ."""

from pathlib import Path

import pytest

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.settings import load_settings
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import build_jd_record


@pytest.fixture(scope="module")
def context():
    kb = Path(__file__).resolve().parents[3] / "kb-builder/out/snapshot/kb-2026-12-25-2"
    if not (kb / "manifest.json").exists():
        pytest.skip("Thiếu snapshot KB")
    return CvContext.create(load_settings(), KBSnapshot.from_dir(kb), hmac_key="test")


def jd(context, *lines, title="Backend Developer", **fields):
    return build_jd_record(dict(jd_id="j", title=title, requirements=list(lines), **fields), context)


@pytest.mark.parametrize("title,groups", [
    ("Tester (Manual & API)", ["QA"]),
    ("Manual Tester (Web-Mobile)", ["QA"]),
    ("UI/UX Designer", ["Design"]),
    ("Associate Technical Product Manager (API)", ["Business"]),
    ("BA kiêm Tester", ["Business", "QA"]),
    ("System Engineer and Business Analyst", ["DevOps", "Business"]),
    ("ML Platform Engineer", ["DevOps", "AI/ML"]),
])
def test_title_groups(context, title, groups):
    record = jd(context, "Python", title=title, responsibilities=["Develop backend API", "Build REST API"])
    assert [g["group"] for g in record.target_groups] == groups


def test_preferred_clause(context):
    record = jd(context, "Tối thiểu 3 năm kinh nghiệm UI/UX; ưu tiên ứng viên có kinh nghiệm sản phẩm thực tế.")
    first, second = record.criteria[1:]
    assert first.required and first.fields["min_months"] == 36 and not second.required


@pytest.mark.parametrize("joint,required", [
    (", trong đó ", True), (", ưu tiên ", False), ("; preferably ", False), (". Preferred: ", False),
])
def test_two_durations(context, joint, required):
    record = jd(context, f"5 năm kinh nghiệm Python{joint}2 năm kinh nghiệm Spark")
    ids = context.matcher.alias_to_skill
    assert [(c.criterion_id, c.fields["concept_id"], c.fields["min_months"], c.required)
            for c in record.criteria[1:]] == [("XS01", ids["python"], 60, True), ("XS02", ids["spark"], 24, required)]


def test_decimal_duration(context):
    record = jd(context, "5 năm Python, trong đó ít nhất 2,5 năm Spark")
    assert [c.fields["min_months"] for c in record.criteria[1:]] == [60, 30]


@pytest.mark.parametrize("line", [
    "MongoDB or other NoSQL databases, DBA knowledge preferred!", "Java, Spring là một lợi thế", "Ưu tiên có AWS",
])
def test_preference_applies_to_whole_line(context, line):
    criteria = jd(context, line).criteria[1:]
    assert criteria and all(not c.required for c in criteria)


@pytest.mark.parametrize("prefix", ["Tối đa", "Dưới"])
def test_upper_bound(context, prefix):
    record = jd(context, f"{prefix} 3 năm kinh nghiệm Java")
    assert record.meta.min_years is None
    assert not any("min_months" in c.fields for c in record.criteria)


def test_form_stronger_than_skill(context):
    skill, role = jd(context, "Ít nhất 1 năm React", min_years=5).criteria[1:]
    assert skill.fields["min_months"] == 12
    assert role.type == "experience_relevant" and role.required and role.fields["min_months"] == 60
    assert "title" not in role.fields


def test_form_keeps_one_total_when_role_unknown(context):
    record = jd(context, "1 năm kinh nghiệm", title="XYZ", min_years=5)
    total, = record.criteria[1:]
    assert total.criterion_id == "XT" and total.fields["min_months"] == 60


def test_preference_does_not_cancel_form(context):
    record = jd(context, "Ưu tiên 3 năm kinh nghiệm", title="XYZ", min_years=3)
    total, = record.criteria[1:]
    assert total.criterion_id == "XT" and total.required
    role, = jd(context, "Ưu tiên 3 năm ở vị trí tương đương", min_years=3).criteria[1:]
    assert role.criterion_id == "XR01" and role.required and role.fields["source"] == "min_years"


@pytest.mark.parametrize("skills", ["Docker và CI/CD", "Docker và TCP/IP"])
def test_slash_in_skill(context, skills):
    durations = jd(context, f"3 năm kinh nghiệm {skills}").criteria[1:]
    assert len(durations) == 2 and all(c.type == "skill_duration" and "any_of" not in c.fields for c in durations)


@pytest.mark.parametrize("skills", ["Java/Kotlin", "Kubernetes or EKS", "ReactJS, VueJS"])
def test_duration_options(context, skills):
    duration, = jd(context, f"1-3 năm {skills}").criteria[1:]
    assert len(duration.fields["any_of"]) == 2
    assert (duration.fields["min_months"], duration.fields["max_months"]) == (12, 36)


@pytest.mark.parametrize("intro,expected", [
    ("Yêu thích công nghệ, quan tâm đến", False), ("Có kinh nghiệm trong", True),
    ("Có kiến thức về", True), ("Hiểu biết về", True),
])
def test_domain(context, intro, expected):
    record = jd(context, f"{intro} lĩnh vực tài chính (Fintech)")
    assert any(c.type == "domain" for c in record.criteria) == expected


@pytest.mark.parametrize("prefix", ["3 năm ở vị trí ", "3 năm kinh nghiệm ở vị trí "])
def test_named_role(context, prefix):
    role, same = jd(context, prefix + "Project Manager", prefix + "tương đương", title="Business Analyst").criteria[1:]
    assert role.type == same.type == "experience_relevant"
    assert role.fields["title"] == "Project Manager" and "title" not in same.fields


@pytest.mark.parametrize("source", ["requirements", "language_required"])
def test_language_alternatives(context, source):
    lines = ["TOEIC 900 hoặc JLPT N3", "TOEIC 600 hoặc JLPT N2"]
    record = build_jd_record({"jd_id": "j", "title": "Developer", "skills": ["Java"], source: lines}, context)
    a, b, c, d = [x.fields for x in record.criteria if x.type == "language"]
    assert isinstance(a["alt_group"], str)
    assert a["alt_group"] == b["alt_group"] != c["alt_group"] == d["alt_group"]
    independent = jd(context, "TOEIC 900 và JLPT N3").criteria[1:]
    assert len(independent) == 2 and all("alt_group" not in x.fields for x in independent)


@pytest.mark.parametrize("header", [
    "Thành thạo các giao thức:", "Có kinh nghiệm nghiên cứu hoặc triển khai các bài toán về:",
])
def test_intro(context, header):
    record = jd(context, header, "Java")
    assert [c.criterion_id for c in record.criteria] == ["T", "S01"]
    assert jd(context, header).criteria[1].criterion_id == "R01"


def test_keep_checkable_line_before_list(context):
    line = "Có kinh nghiệm quản lý đội ngũ từ 10 người:"
    assert jd(context, line, "Java").criteria[1].text_raw == line
    assert jd(context, "Thành thạo Java:", "Python").criteria[1].text_raw == "Java"


def test_domain_interest_is_local(context):
    record = jd(context, "Có kinh nghiệm Java, quan tâm đến lĩnh vực tài chính (Fintech)")
    assert not any(c.type == "domain" for c in record.criteria)
    record = jd(context, "Có kinh nghiệm trong lĩnh vực ecommerce, quan tâm đến lĩnh vực tài chính (Fintech)")
    assert [c.fields["domain"] for c in record.criteria if c.type == "domain"] == ["ecommerce"]
