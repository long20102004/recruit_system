"""Lỗi thấy khi rà giải thích của CV thật (vòng 10): ngày, gạch bị cắt vụn, kỹ năng ở chức danh, cấp bậc, học vấn."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.settings import load_settings
from cvmatch.shared.text_tools.education_and_languages import education_major_group
from cvmatch.shared.text_tools.normalize import parse_ym
from cvmatch.shared.work_timeline import Period
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.cv.step01_unwrap_input import adapt_cv
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import split_description
from cvmatch.stage3_score_and_rank.criteria import Criterion
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import CvFacts, Education, Experience, SkillEvidence
from cvmatch.stage3_score_and_rank.step3_criterion_status import _education, _language
from cvmatch.stage3_score_and_rank.step4_features import _cv_level, _recency
from cvmatch.stage4_explain.reasons import build_reasons

KB = Path(__file__).resolve().parents[3] / "kb-builder/out/snapshot/kb-2026-12-25-2"


@pytest.fixture(scope="module")
def context():
    if not (KB / "manifest.json").exists():
        pytest.skip("Thiếu snapshot KB")
    return CvContext.create(load_settings(), KBSnapshot.from_dir(KB), hmac_key="test")


@pytest.mark.parametrize("text,expected", [
    ("August 1, 2009", "2009-08"), ("January 08, 2017", "2017-01"), ("1 August 2009", "2009-08"),
    ("1st Aug 2009", "2009-08"), ("Aug 2009", "2009-08"), ("Oct-2020", "2020-10"), ("Summer 2009", None),
])
def test_dates_with_day(text, expected):
    assert parse_ym(text) == expected


def test_single_open_job_is_current_even_if_a_later_job_ended():
    job = {"position": "Data Analyst", "start_date": "2018-12", "end_date": None}
    short = {"position": "Developer", "start_date": "2019-01", "end_date": "2022-12"}
    old = {"position": "Tester", "start_date": "2010-01", "end_date": None}
    one = adapt_cv({"experience": [short, job]}, null_end_current="latest")["experiences"]
    assert [bool(x.get("is_current")) for x in one] == [False, True]
    two = adapt_cv({"experience": [job, old]}, null_end_current="latest")["experiences"]
    assert [bool(x.get("is_current")) for x in two] == [True, False]


@pytest.mark.parametrize("text,expected", [
    ("core, Entity framework - Angular 2+, Angularjs.", ["core, Entity framework - Angular 2+, Angularjs."]),
    ("Developer .net, fontend - angular, sql-server.", ["Developer .net, fontend - angular, sql-server."]),
    ("Xây dựng REST API - Tối ưu truy vấn cơ sở dữ liệu", ["Xây dựng REST API", "Tối ưu truy vấn cơ sở dữ liệu"]),
])
def test_dash_only_splits_full_clauses(text, expected):
    assert [p.raw for p in split_description([text], 4) if p.kept] == expected


@pytest.mark.parametrize("negative", ["Chưa từng dùng Kafka", "Không dùng Kafka", "Chưa dùng Kafka"])
def test_title_and_short_lines_are_skill_evidence(context, negative):
    cv = {"experiences": [{"title": "Senior Developer .NET, Angular", "start": "2020-01", "end": "2022-01",
                           "description": ["Java, Spring", negative]}]}
    record = build_cv_record(cv, context)
    names = {context.snapshot.skills[i].name.casefold() for i in record.experiences[0].tech_concepts}
    assert {"angular", "java"} <= names and not any("kafka" in n for n in names)
    assert not context.patterns.has_negation("Dọn mã không dùng trong ứng dụng Java")
    assert len(split_description([f"Viết API bằng Java. {negative}."], 4)) == 2


@pytest.mark.parametrize("major,group", [
    ("Software Engineer", "it"), ("Software Technology", "it"), ("Lập trình mobile", "it"), ("Quản trị mạng", "it"),
    ("Electronics and telecommunication", "related"), ("Điện tử, truyền thông", "related"),
    ("Cơ điện tử", "related"), ("Thiết kế đồ hoạ", "other"), ("General Nursing", None),
])
def test_major_groups(context, major, group):
    assert education_major_group(major, context.lookup) == group


def _status(fields, **edu):
    facts = CvFacts(education=[Education(**{"level": "bachelor", "major_group": None, **edu})])
    return _education(Criterion("E01", "education", True, fields=fields), facts, set(), None, "2026-12")


def test_named_major_and_unknown_major():
    assert _status({"major_names": ["mỹ thuật"]}, level=None, major_raw="Mỹ thuật").status == "met"
    named = {"level": "bachelor", "majors": [], "major_names": ["thiết kế đồ họa"]}
    assert _status(named, major_group="other", major_raw="Thiết kế đồ họa").status == "met"
    assert _status(named, major_group="other", major_raw="Kế toán").status == "partial"
    unclear = _status({"level": "bachelor", "majors": ["it"]}, major_raw="Data Tech")
    assert unclear.status == "partial" and unclear.value["major_unclear"]
    assert _status({"level": "bachelor", "majors": ["it"]}, level="college", major_group="it").status == "not_met"


def test_language_without_level():
    criterion = Criterion("L01", "language", True, fields={"lang": "en", "cefr": None})
    listed = CvFacts(skill_evidence=[SkillEvidence("x", 0.6, "skills")])
    assert _language(criterion, listed, lambda _: "en").status == "partial"
    assert _language(criterion, CvFacts()).status == "unknown"


def test_undated_jobs_keep_title_level():
    prep = load_settings().prep
    job = Experience(0, "job", Period(None, None, False), role_group="QA")
    assert _cv_level(CvFacts(experiences=[job], level_rank=4, level_source="title"), {0: 1.0}, "2026-12", 60, prep) == 4
    assert _cv_level(CvFacts(experiences=[job]), {0: 1.0}, "2026-12", 60, prep) is None


def test_long_ago_is_closer_than_never():
    cv = CvFacts(experiences=[Experience(0, "job", Period("2005-01", "2009-01", False))])
    assert _recency(cv, {0: 1.0}, 0.5, "2026-12", 120) == 119
    assert _recency(cv, {0: 0.0}, 0.5, "2026-12", 120) == 120


def test_reasons_do_not_contradict_each_other():
    top = SimpleNamespace(pos=["relevant_experience"], neg=["months_since_relevant", "level_fit", "title_match"])
    rows = [{"type": "title_level", "status": "met", "value": {}, "text": "Tester", "required": True}]
    out = build_reasons(top, {"relevant_experience": 0.4, "months_since_relevant": 120, "level_fit": None,
                              "title_match": 0.8}, rows)
    assert len(out["pos"]) == 1 and "quy đổi" in out["pos"][0]["text"] and out["neg"] == []
