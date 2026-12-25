"""Hồi quy luồng CV với KB thật, chỉ dùng dữ liệu giả."""

from pathlib import Path

import pytest

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.settings import load_settings
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.cv.step01_check_input import check_cv_input

KB = Path(__file__).resolve().parents[3] / "kb-builder/out/snapshot/kb-2026-12-25-2"


@pytest.fixture(scope="module")
def context():
    if not (KB / "manifest.json").exists():
        pytest.skip(f"Không có snapshot {KB}")
    return CvContext.create(load_settings(), KBSnapshot.from_dir(KB), hmac_key="k", ingest_ym="2026-12")


def job(context, *lines):
    return build_cv_record({"experiences": [{"title": "Developer", "description": list(lines)}]}, context)


def test_negated_skills_do_not_vote(context):
    other = "Đã dùng Hibernate và Spring MVC"
    assert job(context, other, "Đã từng dùng Java, Spring Boot").experiences[0].role_group == "Backend"
    record = job(context, other, "Chưa từng dùng Java, Spring Boot")
    assert record.bullets[1].has_negation
    assert record.experiences[0].role_group is None


@pytest.mark.parametrize("section", ["experiences", "projects"])
def test_false_keeps_end_date(context, section):
    record = build_cv_record({section: [{"is_current": "false", "start": "2023-01", "end": "2024-01"}]}, context)
    (item,) = record.experiences
    assert not item.is_current and item.end_ym == "2024-01"


def test_team_size_is_numeric(context):
    record = build_cv_record({"projects": [{"team_size": "5"}]}, context)
    assert record.experiences[0].kind == "project_team"


def test_typed_fields_keep_missing_and_null(context):
    projects = [{"name": "  Demo  ", "extra": 1}, {"is_current": None, "team_size": None}]
    first, second = check_cv_input({"projects": projects}, context).raw_json["projects"]
    assert "is_current" not in first and "team_size" not in first
    assert first["name"] == "  Demo  " and first["extra"] == 1
    assert second["is_current"] is None and second["team_size"] is None


@pytest.mark.parametrize(("title", "expected"), [
    ("Frontend Developer / Backend Developer", "Fullstack"),
    ("Backend Developer / Frontend Developer", "Fullstack"),
    ("Lập trình viên Frontend và Lập trình viên Backend", "Fullstack"),
    ("UI/UX Designer", "Design"),
    ("CI/CD Engineer", None),
    ("clinic it manager", "IT Support"),
    ("senior qc engineer + ba", "QA"),
])
def test_title_priority(context, title, expected):
    assert context.roles.by_title(title).group == expected


@pytest.mark.parametrize("joiner", ["kiêm", "cum"])
def test_multiple_roles(context, joiner):
    assert context.roles.groups_in_title(f"BA {joiner} Tester") == ["Business", "QA"]


def test_mixed_list_item_keeps_evidence_and_refs(context):
    record = job(context, "Built services with React for clients. Never used Kafka in production.",
                 "Wrote unit tests with Java.")
    assert [b.has_negation for b in record.bullets] == [False, True, False]
    ids = context.matcher.alias_to_skill
    spans = {e.concept_id: e.span_id for e in record.skill_evidence}
    assert spans[ids["react"]] == "E0-b0" and ids["kafka"] not in spans
    refs = {s.skill_id: s.bullet_ref for s in record.skills_found}
    assert refs[ids["java"]] == ("experience", 0, 2)


def test_mixed_short_sentences_and_uniform_items(context):
    lines = ["Never used Kafka. React.", "Used Java. Built services.", "Never used Kafka. Never used Java."]
    record = job(context, *lines)
    assert [b.text_raw for b in record.bullets] == ["Never used Kafka.", "React.", *lines[1:]]


@pytest.mark.parametrize(("text", "aliases"), [
    ("React+TypeScript", ["react", "typescript"]),
    ("Java+Spring Boot", ["java", "spring boot"]),
    ("C++", ["c++"]), ("C++/C#", ["c++", "c#"]), ("Notepad++", []), ("C+", []),
])
def test_plus_separator(context, text, aliases):
    matches = context.matcher.find(text.lower())
    assert [m.alias for m in matches] == aliases
    assert [text.lower()[m.start:m.end] for m in matches] == aliases
    assert context.matcher.match_list_item(text) == matches
