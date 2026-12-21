"""S09: truong (C2), GPA (C3), ngoai ngu (C4) - doc tu CV / JD, feature, diem, loi giai thich. Khong DB, khong GPU."""

import pytest

from cvmatch.shared.settings import DEFAULT_CONFIG_DIR, load_settings
from cvmatch.shared.text_tools.education_and_languages import (
    LanguageTests, SchoolCatalog, cv_language_scores, format_gpa, gpa_requirement, language_requirements, parse_gpa,
)
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import build_jd_record

PAT = DEFAULT_CONFIG_DIR / "patterns"


@pytest.fixture(scope="module")
def schools():
    return SchoolCatalog.from_file(PAT / "schools.yaml")


@pytest.fixture(scope="module")
def tests_():
    return LanguageTests.from_file(PAT / "language_tests.yaml")


@pytest.fixture(scope="module")
def settings():
    return load_settings()


@pytest.fixture(scope="module")
def context(settings, kb_mini):
    return CvContext.create(settings, kb_mini, hmac_key="k", ingest_ym="2026-11")


# --------------------------------------------------------------------------- truong


@pytest.mark.parametrize("text, tags", [
    ("Đại học Bách khoa Hà Nội", ["hust", "bach_khoa"]),
    ("Hanoi University of Science and Technology", ["hust", "bach_khoa"]),
    ("Trường ĐH Bách Khoa", ["bach_khoa"]),                       # khong noi ro co so -> chi nhom
    ("ĐH Bách khoa TP.HCM", ["hcmut", "bach_khoa", "dhqg_hcm"]),
    ("Ho Chi Minh City University of Technology and Education", ["hcmute"]),   # khong nham voi hcmut
    ("Dai hoc Bach khoa Ha Noi", ["hust", "bach_khoa"]),           # CV go khong dau
    ("Đại học Kinh tế Quốc dân", []),
    ("Tốt nghiệp đại học công nghệ thông tin", []),                # nganh, khong phai truong
])
def test_school_tags(schools, text, tags):
    assert schools.tags(text) == tags


def test_school_alias_not_major_or_skill(schools):
    """Ten nganh / linh vuc / ky nang khong bi doc thanh truong."""
    for text in ["Kinh nghiệm trong lĩnh vực bưu chính viễn thông", "Hiểu biết kỹ thuật mật mã",
                 "Tốt nghiệp chuyên ngành Khoa học tự nhiên"]:
        assert schools.tags(text) == [], text
    assert schools.tags("University of Engineering and Technology, VNU") == ["uet", "dhqg_hn"]
    assert schools.tags("Trường Đại học Khoa học Tự nhiên - ĐHQG HCM")[0] == "hcmus"


def test_jd_school_side_does_not_expand_groups(schools):
    """JD ghi ten TRUONG -> chi truong do; CV Bach khoa TP.HCM khong dat yeu cau 'Bách khoa Hà Nội'."""
    jd = schools.tags("Ưu tiên tốt nghiệp ĐH Bách khoa Hà Nội", expand_groups=False)
    assert jd == ["hust"]


@pytest.mark.parametrize("raw, out", [
    ("3.2/4", (0.8, 4.0)), ("8,5", (0.85, 10.0)), (3.6, (0.9, 4.0)), ("85/100", (0.85, 100.0)),
    ("7.5 trên 10", (0.7125, 10.0)),            # thang 10 doi theo moc xep loai: 7,5 -> 2,85/4
    ("8/10", (0.8, 10.0)), ("7/10", (0.625, 10.0)), ("9/10", (0.9, 10.0)),   # Gioi = 3,2 · Kha = 2,5 · XS = 3,6
    (None, None), ("giỏi", (0.8, 0.0)), ("Very good", (0.8, 0.0)), ("Trung bình khá", (0.5625, 0.0)), ("5/4", None),
])
def test_parse_gpa(raw, out):
    assert parse_gpa(raw) == out


def test_gpa_ten_scale_follows_grade_bands():
    """6,5/10 (TB kha) khong con dat yeu cau 'Kha' 2,5/4 nhu khi chia tuyen tinh."""
    assert parse_gpa("6.5/10")[0] < parse_gpa("2.5/4")[0] <= parse_gpa("7.0/10")[0]


def test_gpa_requirement_and_format():
    assert gpa_requirement("GPA từ 3.0/4 trở lên") == (0.75, 4.0)
    assert gpa_requirement("Điểm trung bình tích lũy >= 7.0") == (0.625, 10.0)
    assert gpa_requirement("Tốt nghiệp loại Khá trở lên") == (0.625, 0.0)
    assert gpa_requirement("Có 3 năm kinh nghiệm Java") is None
    assert gpa_requirement("Tiếng Anh khá, giao tiếp tốt") is None        # "khá" khong co "loại" / "bằng"
    assert format_gpa(0.8, 4.0) == "3,2/4" and format_gpa(0.85, 10.0) == "8,5/10"
    assert format_gpa(0.7125, 10.0) == "7,5/10" and format_gpa(0.625, 0.0) == "loại Khá"


# --------------------------------------------------------------------------- ngoai ngu


def test_language_scores_share_cefr_scale(tests_):
    toeic = tests_.scores("TOEIC 550+")[0]
    ielts = tests_.scores("IELTS 6.0")[0]
    assert (toeic.lang, toeic.cefr) == ("en", 3.0)                 # B1
    assert ielts.lang == "en" and ielts.cefr == pytest.approx(4.333, abs=1e-3)   # giua B2 va C1
    assert ielts.cefr >= toeic.cefr                                # IELTS 6.0 dat yeu cau TOEIC 550
    assert tests_.scores("ielts 6.5")[0].score == 6.5              # giu dau thap phan
    assert tests_.scores("Tiếng Nhật N2")[0].text == "JLPT N2"
    assert tests_.scores("Tiếng Anh tương đương B2")[0].cefr == 4.0
    assert tests_.scores("IELTS 2020") == [] and tests_.scores("Tiếng Anh giao tiếp tốt") == []
    assert [s.text for s in tests_.scores("TOEIC 2023: 750")] == ["TOEIC 750"]      # nam truoc diem -> bo nam
    assert [s.text for s in tests_.scores("IELTS (2022) 7.0")] == ["IELTS 7.0"]


@pytest.mark.parametrize("line, alt", [
    ("Tiếng Anh TOEIC 600 hoặc tiếng Nhật N3", True),
    ("Tiếng Anh hoặc tiếng Nhật (TOEIC 600 / N3)", True),
    ("TOEIC 550 hoặc IELTS 5.0, tiếng Nhật N3 là lợi thế", False),       # "hoặc" giua hai ky thi tieng Anh
    ("TOEIC 600; tiếng Nhật N3 hoặc tương đương", False),
])
def test_language_requirements_alternatives_across_languages(tests_, line, alt):
    req = language_requirements([line], tests_)
    assert {r["lang"] for r in req} == {"en", "ja"}
    assert all(("alt" in r) == alt for r in req)


def test_language_requirements_take_easiest_alternative(tests_):
    req = language_requirements(["Tiếng Anh: TOEIC từ 550 trở lên hoặc IELTS 5.0", "Tiếng Nhật N3 là lợi thế"], tests_)
    assert req == [{"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}, {"lang": "ja", "cefr": 3.0, "text": "JLPT N3"}]


def test_cv_language_scores(tests_):
    cv = {"languages": [{"language": "Tiếng Anh", "note": "IELTS 6.0"}, {"language": "English", "note": "B2"}],
          "certificates": ["TOEIC 750", "AWS Certified Developer"]}
    assert [s.text for s in cv_language_scores(cv, tests_)] == ["IELTS 6.0", "B2", "TOEIC 750"]


# --------------------------------------------------------------------------- Luong A / B


def _cv(school="Đại học Bách khoa Hà Nội", gpa="3.2/4", note="IELTS 6.0"):
    return {"personal_info": {"email": "a@example.test"},
            "education": [{"school": school, "major": "Khoa học máy tính", "start_year": "2015", "end_year": "2019",
                           "gpa": gpa}],
            "languages": [{"language": "Tiếng Anh", "note": note}] if note else [], "skills": ["Java"]}


def test_cv_ingest_keeps_tags_not_school_name(context):
    record = build_cv_record(_cv(), context)
    e = record.education[0]
    assert e.school_tags == ["hust", "bach_khoa"] and (e.gpa, e.gpa_scale) == (0.8, 4.0)
    assert [(x.lang, x.test, x.text) for x in record.languages] == [("en", "ielts", "IELTS 6.0")]
    assert "school" not in record.anon_json["education"][0] and "gpa" not in record.anon_json["education"][0]
    no_school = build_cv_record(_cv(school=None, gpa=None, note=None), context)
    assert no_school.education[0].school_tags is None and no_school.education[0].gpa is None
    assert no_school.languages == []


def test_cv_ingest_old_prep_reads_nothing(settings, kb_mini):
    old = CvContext.create(load_settings(overrides={"prep": {"patterns": {"schools": None, "language_tests": None}}}),
                           kb_mini, hmac_key="k", ingest_ym="2026-11")
    record = build_cv_record(_cv(), old)
    assert record.education[0].school_tags is None and record.languages == []


def _jd(reqs, **kw):
    return {"jd_id": "J1", "title": "Java Developer", "skills": [{"name": "Java", "required": True}],
            "responsibilities": ["Phát triển REST API bằng Spring Boot cho hệ thống thanh toán"],
            "requirements": reqs, **kw}


def test_jd_reads_requirements(context):
    m = build_jd_record(_jd(["Ưu tiên ứng viên tốt nghiệp các trường Bách Khoa", "GPA từ 3.0/4 trở lên",
                             "Tiếng Anh: TOEIC 550 trở lên"]), context).meta
    assert m.school_tags == ["bach_khoa"] and (m.gpa_min, m.gpa_min_scale) == (0.75, 4.0)
    assert m.lang_req == [{"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}]
    none = build_jd_record(_jd(["Có 2 năm kinh nghiệm Java"]), context).meta
    assert none.school_tags is None and none.gpa_min is None and none.lang_req is None


def test_jd_explicit_fields_win(context):
    m = build_jd_record(_jd(["Ưu tiên Bách khoa"], school_required=["hust", "Đại học FPT"], gpa_min="7/10",
                            language_required="IELTS 6.5"), context).meta
    assert m.school_tags == ["hust", "fpt"] and m.gpa_min == 0.625
    assert m.lang_req[0]["text"] == "IELTS 6.5"


def test_jd_school_needs_context_and_grade_requirement(context):
    m = build_jd_record(_jd(["Có kinh nghiệm trong lĩnh vực bưu chính viễn thông",
                             "Tốt nghiệp loại Khá trở lên"]), context).meta
    assert m.school_tags is None and (m.gpa_min, m.gpa_min_scale) == (0.625, 0.0)


def test_cv_grade_from_education_text(context):
    cv = _cv(gpa=None)
    cv["education"][0]["description"] = "Tốt nghiệp loại Giỏi"
    e = build_cv_record(cv, context).education[0]
    assert (e.gpa, e.gpa_scale) == (0.8, 0.0)
