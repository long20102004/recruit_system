"""T04: Luong A, A1-A9. Test vang = CV mau cua thiet ke 04 (cac bang 'Ket qua va noi luu')."""

import copy
import json

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.text_tools.normalize import strip_diacritics
from cvmatch.stage1_prepare_documents.cv.step03_anonymize import scrub_text, _name_regex
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import split_description
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, DuplicateCV, InMemoryDedup
from cvmatch.stage1_prepare_documents.cv.cv_input_schema import InvalidCV

from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

SAMPLE = json.loads((FIXTURES / "cv" / "cv_sample.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def context(kb_mini):
    return CvContext.create(load_settings(), kb_mini, hmac_key="test-key", ingest_ym="2026-11")


@pytest.fixture(scope="module")
def record(context):
    return build_cv_record(copy.deepcopy(SAMPLE), context)


def cv_with(**changes):
    d = copy.deepcopy(SAMPLE)
    d.update(changes)
    return d


# ------------------------------------------------------------------ test vang CV mau


def test_a05_cv_skill_table(record):
    got = {s.skill_id: (s.ev, s.source_field, s.evidence_snippet, s.last_used) for s in record.skills_found}
    assert got == {
        "S0002": (1.0, "experiences[0].description[0]", "xây dựng api thanh toán bằng spring boot", "2026-11"),
        "S0015": (1.0, "experiences[0].description[1]", "tối ưu truy vấn postgresql, giảm 40% thời gian", "2026-11"),
        "S0001": (0.8, "experiences[0].technologies[0]", "java", "2026-11"),       # Java
        "S0021": (0.8, "experiences[0].technologies[2]", "kafka", "2026-11"),      # Kafka
        "S0019": (0.6, "skills[3]", "docker", None),                               # Docker
    }
    refs = {s.skill_id: s.bullet_ref for s in record.skills_found}
    assert refs["S0002"] == ("experience", 0, 0) and refs["S0015"] == ("experience", 0, 1)
    assert refs["S0019"] is None
    assert record.unknown_skills == []


def test_a06_meta(record):
    m = record.meta
    assert m.location == "ho_chi_minh"
    assert m.years_experience == 4.7          # 2022-03 .. 2026-11 (dang lam) = 56 thang
    assert m.intern_months == 0
    assert (m.role_group, m.level_rank, m.level_source) == ("Backend", 4, "title")
    assert m.major_group == "it"
    (e,) = record.experiences
    assert (e.kind, e.title_raw, e.role_group, e.role_group_src, e.start_ym, e.end_ym, e.months,
            e.dates_quality) == ("job", "senior java developer", "Backend", "rule", "2022-03", "2026-11",
                                 56, "ok")
    (ed,) = record.education
    assert (ed.major_raw, ed.major_group, ed.status, ed.end_year) == ("kỹ thuật phần mềm", "it", "graduated", 2020)


def test_a07_bullets(record):
    assert record.meta.n_bullets == 2
    b0, b1 = record.bullets
    assert (b0.section, b0.item_idx, b0.pos) == ("experience", 0, 0)
    assert b0.text_raw == "Xây dựng API thanh toán bằng Spring Boot"
    assert b0.context_text == "senior java developer: xây dựng api thanh toán bằng spring boot"
    assert b1.text_raw == "Tối ưu truy vấn PostgreSQL, giảm 40% thời gian"
    assert b1.context_text == "senior java developer: tối ưu truy vấn postgresql, giảm 40% thời gian"
    assert not (b0.has_negation or b0.is_coursework or b1.has_negation or b1.is_coursework)


def test_a01_a02_record_header(record):
    assert record.raw_json["experiences"][0]["is_current"] is True
    assert record.raw_json["education"][0]["end"] == "2020-12"   # A1 sua ngay
    assert record.flags == []
    assert len(record.content_hash) == 64
    assert record.candidate_key.startswith("hmac:") and "a.nguyen" not in record.candidate_key
    assert (record.version, record.is_latest) == (1, True)
    assert record.ontology_version == "kb-mini-test" and record.pipeline_version == "prep-2.4"


# ------------------------------------------------------------------ an danh


def test_a03_anonymized_no_pii(record):
    dumped = json.dumps(record.anon_json, ensure_ascii=False).lower() + record.embed_text.lower()
    for pii in ("nguyễn văn a", "a.nguyen@example.com", "0901234567", "1998", "bách khoa"):
        assert pii not in dumped
    assert "school" not in record.anon_json["education"][0]
    assert record.raw_json["full_name"] == "Nguyễn Văn A"  # vung goc van giu


def test_a03_scrub_name_email_phone_in_free_text(context):
    d = cv_with(summary="Tôi là Nguyễn Văn A (nguyen van a), email a@x.vn, sđt +84 901 234 567. "
                        "Backend developer.")
    r = build_cv_record(d, context)
    s = r.anon_json["summary"]
    assert "nguyễn văn a" not in s and "nguyen van a" not in s
    assert "a@x.vn" not in s and "901" not in s
    assert "backend developer" in s


def test_scrub_keeps_normal_numbers():
    assert scrub_text("Giảm 40% thời gian trong 2023", _name_regex("Trần B")) == "Giảm 40% thời gian trong 2023"


# ------------------------------------------------------------------ A1, A2


def test_a01_invalid_schema(context):
    with pytest.raises(InvalidCV) as e:
        build_cv_record(cv_with(experiences="không phải danh sách"), context)
    assert e.value.errors[0]["loc"][0] == "experiences"
    with pytest.raises(InvalidCV):
        build_cv_record(["không phải object"], context)


def test_a01_flags_date_unparsed_and_low_content(context):
    d = cv_with()
    d["experiences"][0]["start"] = "mùa xuân năm ngoái"
    r = build_cv_record(d, context)
    assert "date_unparsed" in r.flags and "years_uncertain" in r.flags
    assert r.meta.years_experience is None
    assert r.experiences[0].dates_quality == "missing"

    r2 = build_cv_record({"full_name": "X", "email": "x@y.z", "summary": "Tôi thích lập trình"}, context)
    assert "low_content" in r2.flags and r2.meta.years_experience == 0.0


def test_a02_duplicate_and_new_version(kb_mini):
    dedup = InMemoryDedup()
    c = CvContext.create(load_settings(), kb_mini, hmac_key="k", ingest_ym="2026-11", dedup=dedup)
    r1 = build_cv_record(copy.deepcopy(SAMPLE), c)
    dedup.add(r1)
    with pytest.raises(DuplicateCV) as e:
        build_cv_record(copy.deepcopy(SAMPLE), c)
    assert e.value.existing_cv_id == r1.cv_id
    r2 = build_cv_record(cv_with(summary="Backend developer 5 năm", email=" A.Nguyen@Example.com "), c)
    assert (r2.version, r2.replaces_cv_id, r2.candidate_key) == (2, r1.cv_id, r1.candidate_key)


def test_a02_no_identity(context):
    d = cv_with()
    d.pop("email"), d.pop("phone")
    assert "no_identity" in build_cv_record(d, context).flags
    d2 = cv_with(email=None, phone="+84 901 234 567")
    d3 = cv_with(email=None, phone="0901234567")
    assert build_cv_record(d2, context).candidate_key == build_cv_record(d3, context).candidate_key


# ------------------------------------------------------------------ A6 so nam, A4 khong dau, A7 co


def test_a06_overlap_merged(context):
    d = cv_with(experiences=[
        {"title": "Java Developer", "start": "2019-01", "end": "2020-06", "description": []},
        {"title": "Backend Developer", "start": "2020-03", "end": "2022-12", "description": []},
    ])
    r = build_cv_record(d, context)
    assert r.meta.years_experience == 4.0          # 48 thang, khong phai 52
    assert [e.title_raw for e in r.experiences] == ["backend developer", "java developer"]  # moi -> cu


def test_a06_intern_separate_and_inferred_level(context):
    d = cv_with(experiences=[
        {"title": "Thực tập sinh Tester", "start": "2021-01", "end": "2021-06"},
        {"title": "Lập trình viên Java", "start": "2021-07", "end": "2023-06"},
    ])
    r = build_cv_record(d, context)
    assert r.meta.intern_months == 6
    assert r.meta.years_experience == 2.0
    assert (r.meta.level_rank, r.meta.level_source) == (2, "inferred")   # 2 nam -> Junior
    assert r.experiences[1].kind == "intern"


def test_a06_role_not_guessed_from_keywords(context):
    """Chức danh chung chung: không đoán nhóm từ từ khóa trong mô tả nữa (hay sai trên CV thật); chỉ dựa kỹ năng, thiếu thì
    để trống."""
    d = cv_with(experiences=[{
        "title": "Kỹ sư phần mềm", "start": "2023-01", "end": "2024-01",
        "description": ["Viết test case và kiểm thử tự động bằng Selenium", "Báo cáo bug cho đội phát triển"],
    }])
    e = build_cv_record(d, context).experiences[0]
    assert (e.role_group, e.role_group_src) == (None, None)


def test_a06_education_studying(context):
    d = cv_with(education=[{"school": "ĐH X", "major": "Công nghệ thông tin", "end": "đang học"}])
    (ed,) = build_cv_record(d, context).education
    assert ed.status == "studying"
    d2 = cv_with(education=[{"school": "ĐH X", "major": "Toán tin", "end": "06/2027"}])
    (ed2,) = build_cv_record(d2, context).education
    assert (ed2.status, ed2.expected_end_ym, ed2.major_group) == ("studying", "2027-06", "related")


def test_a04_no_diacritics_flag(context):
    d = cv_with(summary=strip_diacritics("Lập trình viên backend có kinh nghiệm xây dựng hệ thống "
                                         "thanh toán cho khách hàng doanh nghiệp và tối ưu cơ sở dữ liệu"))
    d["experiences"][0]["description"] = [strip_diacritics(x) for x in d["experiences"][0]["description"]]
    assert "no_diacritics" in build_cv_record(d, context).flags


def test_a07_flags_and_paragraph_split(context):
    d = cv_with(projects=[{
        "name": "Đồ án tốt nghiệp",
        "description": "• Bài tập lớn môn Cơ sở dữ liệu: thiết kế CSDL thư viện\n"
                       "• Chưa từng triển khai Kubernetes trên production. Tự học Docker qua tài liệu.\n"
                       "03/2020 - 06/2021\n- Ngắn quá",
    }])
    r = build_cv_record(d, context)
    pb = [b for b in r.bullets if b.section == "project"]
    assert [b.text_raw for b in pb] == [
        "Bài tập lớn môn Cơ sở dữ liệu: thiết kế CSDL thư viện",
        "Chưa từng triển khai Kubernetes trên production.",
        "Tự học Docker qua tài liệu.",
    ]
    assert pb[0].is_coursework and pb[1].has_negation
    assert pb[0].context_text.startswith("đồ án tốt nghiệp: ")
    assert r.meta.n_bullets == 2 + 3


def test_split_description_keeps_tech_dots():
    parts = split_description("Dùng Node.js và ASP.NET Core cho API. Viết 3.5 nghìn dòng test.", 4)
    assert [p.raw for p in parts] == ["Dùng Node.js và ASP.NET Core cho API.", "Viết 3.5 nghìn dòng test."]


def test_unknown_skill(context):
    d = cv_with(skills=["Java", "Figma", "Làm việc nhóm tốt và chịu được áp lực công việc cao"])
    r = build_cv_record(d, context)
    assert [u.text for u in r.unknown_skills] == ["figma"]   # cum dai qua khong coi la ten ky nang


def test_deterministic(context):
    a = build_cv_record(copy.deepcopy(SAMPLE), context).model_dump(exclude={"cv_id"})
    b = build_cv_record(copy.deepcopy(SAMPLE), context).model_dump(exclude={"cv_id"})
    assert a == b
