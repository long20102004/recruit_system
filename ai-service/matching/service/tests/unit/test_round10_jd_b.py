"""Kiểm tra tách dòng, ngoại ngữ và tên ngành trong JD."""

from pathlib import Path

import pytest

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.settings import load_settings
from cvmatch.shared.text_tools.education_and_languages import language_requirements
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import build_jd_record


@pytest.fixture(scope="module")
def context(kb_mini):
    path = Path(__file__).resolve().parents[3] / "kb-builder/out/snapshot/kb-2026-12-25-2"
    kb = KBSnapshot.from_dir(path) if (path / "manifest.json").exists() else kb_mini
    return CvContext.create(load_settings(), kb, hmac_key="test")


def jd(context, *requirements, **fields):
    return build_jd_record(dict(jd_id="j", title="Developer", requirements=list(requirements), **fields), context)


INTRO = "Tích hợp và làm việc với các giao tiếp phần cứng:"
DETAIL = "Kiểm thử kết nối với thiết bị ngoại vi"


@pytest.mark.parametrize("multiline", [True, False])
def test_children(context, multiline):
    lines = [INTRO, "- UART", "SPI", "I2C", "RS232/RS485", DETAIL]
    record = jd(context, responsibilities=["\n".join(lines)] if multiline else lines)
    a, b = record.criteria[1:]
    assert a.text_raw == INTRO + " UART, SPI, I2C, RS232/RS485"
    assert a.fields["line"] == 0 and b.fields["line"] == (0 if multiline else 5)
    assert b.text_raw == DETAIL


def test_stop_at_short_verb(context):
    record = jd(context, responsibilities=[INTRO, "UART", "Kiểm thử API", "SPI", DETAIL])
    assert [c.text_raw for c in record.criteria[1:]] == [INTRO + " UART", DETAIL]
    short, = jd(context, responsibilities=["Tích hợp:", "UART", "SPI"]).criteria[1:]
    assert short.text_raw == "Tích hợp: UART, SPI"


def test_intro_before_sentences(context):
    record = jd(context, responsibilities=[INTRO, DETAIL, "Phát triển firmware cho thiết bị"])
    assert [c.text_raw for c in record.criteria[1:]] == [DETAIL, "Phát triển firmware cho thiết bị"]


@pytest.mark.parametrize("header", ["Kỹ năng:", "Yêu cầu:", INTRO])
def test_short_skills(context, header):
    record = jd(context, header, "SQL", "AWS", "Python")
    assert [(c.type, c.text_raw) for c in record.criteria[1:]] == [
        ("skill_group", name) for name in ("SQL", "AWS", "Python")]


@pytest.mark.parametrize("tail", ["phân tích và báo cáo", "phân tích, tổng hợp và báo cáo.", "test and deploy"])
def test_shared_object(context, tail):
    line = "Theo dõi các chỉ số và dữ liệu đang xử lý, " + tail
    assert [c.text_raw for c in jd(context, responsibilities=[line]).criteria[1:]] == [line]


def test_separate_objects(context):
    line = "Theo dõi các chỉ số, phân tích và báo cáo kết quả"
    assert [c.text_raw for c in jd(context, responsibilities=[line]).criteria[1:]] == line.split(", ")


@pytest.mark.parametrize("heading", ["THU THẬP VÀ XỬ LÝ DỮ LIỆU", "XÂY DỰNG DASHBOARD VÀ BÁO CÁO",
                                     "4. MLOps & AI Deployment"])
def test_heading(context, heading):
    record = jd(context, responsibilities=[heading, "- " + DETAIL])
    assert [c.text_raw for c in record.criteria[1:]] == [DETAIL]
    assert heading.removeprefix("4. ") not in record.query_text_v2


def test_uppercase_and_numbered_lists(context):
    lines = ["Xây dựng hệ thống dữ liệu", "Kiểm thử hệ thống dữ liệu"]
    upper = [line.upper() for line in lines]
    assert [c.text_raw for c in jd(context, responsibilities=upper).criteria[1:]] == upper
    numbered = ["1. " + lines[0], "2. " + lines[1], DETAIL]
    assert [c.text_raw for c in jd(context, responsibilities=numbered).criteria[1:]] == [*lines, DETAIL]
    mixed = ["4. MLOps & AI Model Deployment", upper[0]]
    assert [c.text_raw for c in jd(context, responsibilities=mixed).criteria[1:]] == [mixed[0][3:], upper[0]]


@pytest.mark.parametrize("line", ["Professional working proficiency in English, written and spoken.",
                                  "Có khả năng giao tiếp bằng tiếng Anh",
                                  "Đọc hiểu tài liệu tiếng Anh chuyên ngành; ...",
                                  "Tiếng Anh giao tiếp tốt"])
def test_language_without_score(context, line):
    record = jd(context, line)
    c, = record.criteria[1:]
    assert c.type == "language" and c.required
    assert c.fields == {"lang": "en", "cefr": None, "text": line}
    assert record.meta.lang_req is None


def test_language_task(context):
    line = "Viết tài liệu kỹ thuật bằng tiếng Anh cho API"
    c, = jd(context, line).criteria[1:]
    assert c.type == "responsibility" and c.text_raw == line
    c, = jd(context, responsibilities=["Có khả năng giao tiếp bằng tiếng Anh"]).criteria[1:]
    assert c.type == "responsibility"


def test_preferred_languages(context):
    c, = jd(context, "Ưu tiên: Giao tiếp tiếng Anh").criteria[1:]
    assert c.type == "language" and not c.required
    a, b = jd(context, preferred=["Giao tiếp tiếng Anh hoặc tiếng Nhật"]).criteria[1:]
    assert not a.required and not b.required and a.fields["alt_group"] == b.fields["alt_group"]
    assert {a.fields["lang"], b.fields["lang"]} == {"en", "ja"}


def test_language_score_precedence(context):
    line = "Giao tiếp tiếng Anh"
    score = {"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}
    assert language_requirements([line, "TOEIC 550"], context.language_tests) == [score]
    record = jd(context, line, language_required=["TOEIC 550", "Tiếng Nhật giao tiếp"])
    a, b = record.criteria[1:]
    assert a.criterion_id == "L01" and a.fields == score
    assert b.criterion_id == "L02" and b.fields["lang"] == "ja" and b.fields["cefr"] is None
    assert record.meta.lang_req == [score]
    c, = jd(context, "TOEIC 550", preferred=[line]).criteria[1:]
    assert c.fields == score and c.required


@pytest.mark.parametrize("line,names,groups", [
    ("Tốt nghiệp Đại học các chuyên ngành Điện tử viễn thông, Điều khiển tự động, Cơ điện tử, CNTT hoặc liên quan",
     ["điện tử viễn thông", "điều khiển tự động", "cơ điện tử", "cntt"], ["it", "related"]),
    ("Bachelor's degree in Computer Science, Electronics or related field",
     ["computer science", "electronics"], ["it", "related"]),
    ("Tốt nghiệp Cao đẳng/Đại học ngành Thiết kế đồ họa, Mỹ thuật hoặc tương đương.",
     ["thiết kế đồ họa", "mỹ thuật"], []),
    ("Major in Economics", ["economics"], []),
    ("Tốt nghiệp Đại học chuyên ngành Tài chính, Ngân hàng", ["tài chính", "ngân hàng"], []),
    ("Tốt nghiệp Đại học CNTT hoặc ngành liên quan", ["cntt"], ["it", "related"]),
    ("Đại học ngành Mỹ thuật và các ngành liên quan", ["mỹ thuật"], ["related"]),
    ("Tốt nghiệp Đại học Bách khoa Hà Nội", None, ["any"]),
    ("Tốt nghiệp Đại học chính quy", None, ["any"]),
    ("Tốt nghiệp Đại học CNTT hoặc kinh nghiệm tương đương", ["cntt"], ["it"]),
    ("Tốt nghiệp Cao đẳng trở lên.", None, ["any"]),
    ("Tốt nghiệp Đại học ngành liên quan", None, ["related"]),
    ("Bachelor's degree from an accredited college", None, ["any"]),
    ("A bachelor's degree is required.", None, ["any"]),
])
def test_major_names(context, line, names, groups):
    c, = jd(context, line).criteria[1:]
    assert c.type == "education" and c.fields["majors"] == groups
    if names is None:
        assert "major_names" not in c.fields
    else:
        assert c.fields["major_names"] == names


@pytest.mark.parametrize("line,majors,replaceable", [
    ("Tốt nghiệp Đại học chuyên ngành CNTT, ĐTVT hoặc tương đương", ["it", "related"], False),
    ("Tốt nghiệp Đại học ngành CNTT hoặc kinh nghiệm tương đương", ["it"], True),
    ("Bachelor's degree or equivalent", ["any"], True),
    ("Bachelor's degree in Computer Science or equivalent work experience", ["it"], True),
    ("Tốt nghiệp Đại học ngành có liên quan", ["related"], False),
])
def test_equivalent_after_majors_is_not_experience(context, line, majors, replaceable):
    fields = next(c.fields for c in jd(context, line).criteria if c.type == "education")
    assert fields["majors"] == majors and (fields["equivalent_months"] is not None) == replaceable
