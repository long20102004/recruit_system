"""Danh gia tieu chi JD v2 tren fixture gan nhan thu cong."""

import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
import yaml

from cvmatch.shared.settings import load_settings
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.jd.step08_embed import _f1, embed_jd_records
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import build_jd_record

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "jd_criteria"
PREFIXES = {
    "title_level": "T", "experience_total": "XT", "responsibility": "R", "skill_group": "S",
    "experience_relevant": "XR", "skill_duration": "XS", "context_duration": "XC",
    "domain": "D", "education": "E", "certification": "C", "language": "L",
}


@pytest.fixture(scope="module")
def context(kb_mini):
    return CvContext.create(load_settings(), kb_mini, hmac_key="test")


def _options(fields):
    return frozenset(item for option in fields.get("options", []) for item in option.items())


def _similarity(label, criterion):
    expected, actual = _options(label["fields"]), _options(criterion.fields)
    if expected or actual:
        return 2.0 if expected == actual else 0.0
    if normalize(label["text"]) == normalize(criterion.text_raw):
        return 1.0
    a, b = (set(re.findall(r"[\w+#]+", normalize(t))) for t in (label["text"], criterion.text_raw))
    return len(a & b) / len(a | b) if a or b else 0.0


def _match(labels, criteria):
    """Ghep 1-1, uu tien option set hoac van ban trung khop truoc diem overlap."""
    candidates = [(_similarity(label, c), label["type"] == c.type, i, j)
                  for i, label in enumerate(labels) for j, c in enumerate(criteria)]
    matches, used = {}, set()
    for score, _, i, j in sorted(candidates, reverse=True):
        if score >= 0.4 and i not in matches and j not in used:
            matches[i] = criteria[j]
            used.add(j)
    return matches, [c for j, c in enumerate(criteria) if j not in used]


def test_jd_skills_field_is_the_only_skill_group_source(context):
    """M12 D-1: co `skills` -> moi `skill_group` lay tu `skills`; dong yeu cau ky nang thanh trach nhiem hoac bo khi da
    nam trong `skills`; so nam, bang cap, ngoai ngu van doc tu dong yeu cau."""
    for path in sorted(FIX.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        record = build_jd_record(raw, context)
        groups = [c for c in record.criteria if c.type == "skill_group"]
        assert groups and all(c.fields["source"] == "skills" for c in groups), path.name
        names = {s["name"] for s in raw["skills"]}
        assert {c.text_raw for c in groups} <= names
        no_skills = dict(raw)
        no_skills.pop("skills")
        other = {c.type for c in build_jd_record(no_skills, context).criteria} - {"skill_group", "responsibility"}
        assert other <= {c.type for c in record.criteria}, path.name


def test_fixture_accuracy(context):
    expected = yaml.safe_load((FIX / "expected.yaml").read_text(encoding="utf-8"))
    assert set(expected) == {p.name for p in FIX.glob("*.json")}
    hits, totals = Counter(), Counter()
    for name, labels in expected.items():
        # M12 D-1: JD co `skills` khong con doan nhom ky nang tu cau yeu cau. Bo `skills` de kiem duong doan tu van ban.
        raw = json.loads((FIX / name).read_text(encoding="utf-8"))
        raw.pop("skills", None)
        labels = [label for label in labels if label["fields"].get("source") != "skills"]
        record = build_jd_record(raw, context)
        matches, extras = _match(labels, record.criteria)
        mismatches = [f"extra {c.type} {c.text_raw!r}" for c in extras]
        totals["type"] += max(len(labels), len(record.criteria))
        totals["required/preferred"] += max(len(labels), len(record.criteria))
        totals["OR-group"] += sum(len(_options(c.fields)) > 1 for c in extras)
        for i, label in enumerate(labels):
            c = matches.get(i)
            kind = label["type"]
            hits["type"] += bool(c and c.type == kind)
            hits["required/preferred"] += bool(c and c.required == label["required"])
            if len(_options(label["fields"])) > 1:
                totals["OR-group"] += 1
                hits["OR-group"] += bool(c and _options(c.fields) == _options(label["fields"]))
            expected_values = (kind, label["required"], label["fields"])
            actual_values = (c.type, c.required, c.fields) if c else None
            if expected_values != actual_values:
                mismatches.append(f"{label['text']!r} expected {expected_values!r}, extracted {actual_values!r}")
        print(f"\n{name} ({len(labels)} labelled, {len(record.criteria)} extracted)")
        print("\n".join(f"  {line}" for line in mismatches) or "  no mismatches")
        counts = Counter()
        for c in record.criteria:
            counts[c.type] += 1
            suffix = "" if c.type in ("title_level", "experience_total") else f"{counts[c.type]:02d}"
            assert c.criterion_id == PREFIXES[c.type] + suffix
            assert c.critical is False
            assert (c.jd_id, c.version) == (record.jd_id, record.version)
        assert [c.criterion_id for c in record.criteria].count("T") == 1
        assert len(record.target_groups) <= 2

    thresholds = {"type": 0.95, "required/preferred": 0.95, "OR-group": 1}
    for name, minimum in thresholds.items():
        assert totals[name] > 0
        accuracy = hits[name] / totals[name]
        print(f"{name} accuracy {accuracy:.2%} ({hits[name]}/{totals[name]})")
        assert accuracy >= minimum


def test_compound_split(context):
    raw = {"jd_id": "split", "title": "Developer", "responsibilities": [
        "Thiết kế luồng xử lý và vận hành cụm Kafka; kiểm thử cơ chế khôi phục.",
        "Design a data pipeline, and test its rollback procedure.",
        "Thiết kế và phát triển API cho hệ thống thanh toán.",
        "Build the release tool; publish notes to the team.",
    ]}
    record = build_jd_record(raw, context)
    rows = [c for c in record.criteria if c.type == "responsibility"]
    assert [(c.text_raw, c.fields["part"]) for c in rows] == [
        ("Thiết kế luồng xử lý", 0), ("vận hành cụm Kafka", 1),
        ("kiểm thử cơ chế khôi phục.", 2), ("Design a data pipeline", 0),
        ("test its rollback procedure.", 1),
        ("Thiết kế và phát triển API cho hệ thống thanh toán.", 0),
        ("Build the release tool; publish notes to the team.", 0),
    ]


def test_header_switching_and_noise_removal(context):
    record = build_jd_record({"jd_id": "headers", "title": "Backend Developer", "company_intro": "Company text",
                           "benefits": ["Free lunches"], "requirements": [
                               "Requirements:", "Java", "Not Now Allow", "Nice to have:", "Docker",
                               "Ưu tiên:", "Git", "Benefits:", "Free parking", "Yêu cầu:", "Kafka",
                               "Ưu tiên: Figma", "Send your CV to us.", "Attention to detail.",
                           ], "responsibilities": ["KEY RESPONSIBILITIES:", "Build tools for API retries.",
                                                   "Nice to have:", "Test the deployment script."]}, context)
    assert [(c.text_raw, c.required) for c in record.criteria[1:]] == [
        ("Build tools for API retries.", True), ("Test the deployment script.", False),
        ("Java", True), ("Docker", False), ("Git", False), ("Kafka", True), ("Figma", False),
    ]
    assert record.query_text_v2.splitlines() == [
        "title: Backend Developer", "level: ", "responsibilities: Build tools for API retries.",
        "required: Java · Kafka", "preferred: Test the deployment script. · Docker · Git · Ưu tiên: Figma",
    ]
    assert record.target_groups == [{"group": "Backend", "conf": 1.0}]


def test_target_groups_require_dominant_responsibility_evidence(context):
    responsibilities = [
        "Kiểm thử các luồng khôi phục.",
        "Develop a permissions service.",
        "Maintain the release calendar.",
    ]
    raw = {"jd_id": "roles", "title": "Backend Integration Developer", "responsibilities": responsibilities}
    record = build_jd_record(raw, context)
    assert record.target_groups == [{"group": "Backend", "conf": 0.8}]

    raw["responsibilities"] = [*responsibilities, "Design a test case for each deployment.",
                               "Run Selenium automation for each release."]
    assert [g["group"] for g in build_jd_record(raw, context).target_groups] == ["Backend", "QA"]
    keyword_only = build_jd_record({"jd_id": "keywords", "title": "Junior NLP Integration Specialist",
                                    "responsibilities": ["Maintain the deployment calendar."]}, context)
    assert keyword_only.target_groups == [{"group": "AI/ML", "conf": 1.0}]


def test_unstructured_requirements_keep_source_and_preference(context):
    knowledge = "Nắm vững kiến thức xác suất thống kê ứng dụng trong kiểm định giả thuyết."
    preference = "Sẵn sàng hỗ trợ đồng nghiệp tại chỗ."
    record = build_jd_record({"jd_id": "knowledge", "title": "Developer", "requirements": [
        "Yêu cầu:", knowledge, "Attention to detail.", "Preferred qualifications:", preference,
    ]}, context)
    assert [(c.type, c.text_raw, c.required, c.fields) for c in record.criteria[1:]] == [
        ("responsibility", knowledge, True, {"source": "requirements", "line": 1, "part": 0}),
        ("responsibility", preference, False, {"source": "requirements", "line": 4, "part": 0}),
    ]


@pytest.mark.parametrize(("line", "kind", "fields"), [
    ("2–3 năm kinh nghiệm quản trị Windows Server trong môi trường enterprise", "context_duration",
     {"env_tag": "enterprise", "concept_id": None, "raw_term": "windows server", "min_months": 24, "max_months": 36}),
    ("2+ years with Spring Boot", "skill_duration",
     {"concept_id": "S0002", "raw_term": None, "min_months": 24, "max_months": None}),
    ("Tối thiểu 3 năm kinh nghiệm", "experience_total", {"min_months": 36, "max_months": None}),
    ("3 years of relevant experience", "experience_relevant",
     {"role_groups": ["Backend"], "min_months": 36, "max_months": None}),
    ("3years of backend development experience", "experience_relevant",
     {"role_groups": ["Backend"], "min_months": 36, "max_months": None}),
    ("6–9 tháng kinh nghiệm với Java", "skill_duration",
     {"concept_id": "S0001", "raw_term": None, "min_months": 6, "max_months": 9}),
])
def test_years(context, line, kind, fields):
    record = build_jd_record({"jd_id": "years", "title": "Backend Developer", "requirements": [line]}, context)
    assert (record.criteria[1].type, record.criteria[1].fields) == (kind, fields)


def test_sections_adapter(context):
    record = build_jd_record({
        "id": "dataset", "source_id": "upstream", "sections": {
            "title": "Backend Developer", "summary": "Design secret summary.",
            "r02": "Test the retry policy.", "r01": "Design a client API.",
            "m01": "Java or Windows Server", "p01": "Kinh nghiệm với Git.",
        },
    }, context)
    assert (record.jd_id, record.raw_json["source_id"], record.raw_json["summary"]) == (
        "dataset", "upstream", "Design secret summary.",
    )
    assert record.raw_json.get("company_intro") is None
    assert "secret summary" not in record.query_text_v2
    assert [c.text_raw for c in record.criteria[1:3]] == ["Design a client API.", "Test the retry policy."]
    assert record.criteria[3].fields["options"] == [{"concept_id": "S0001"}, {"raw_term": "windows server"}]
    assert record.criteria[4].required is False

    dev = build_jd_record({"id": "dev", "scenario_family": "QA", "sections": {
        "responsibilities": "Design a test plan. Test the retry policy.",
        "requirements": "Knowledge of Git. At least 2 years of professional experience.",
    }}, context)
    assert dev.raw_json["title"] == "QA"
    assert len(dev.raw_json["responsibilities"]) == len(dev.raw_json["requirements"]) == 2
    assert dev.criteria[-1].criterion_id == "XT"
    preferred = build_jd_record({"jd_id": "alias", "title": "Developer", "nice_to_have": ["Git"]}, context)
    assert preferred.criteria[1].required is False


def test_token_dedup_keeps_longer_and_stable_id(context):
    record = build_jd_record({"jd_id": "dedup", "title": "Developer", "responsibilities": [
        "Test the API endpoints.", "Test the API endpoints endpoints.", "Design a migration plan.",
    ]}, context)
    embed_jd_records([record], FakeEncoder(), context.settings, context.matcher)
    assert [(c.criterion_id, c.text_raw) for c in record.criteria] == [
        ("T", "Developer"), ("R02", "Test the API endpoints endpoints."), ("R03", "Design a migration plan."),
    ]
    assert [t.criterion_id for t in record.criterion_tokens] == ["T", "R02", "R03"]
    assert _f1(np.eye(2, dtype=np.float32), np.array([[1, 0]], dtype=np.float32)) == pytest.approx(2 / 3)


