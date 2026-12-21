"""Loi giai thich bao 2026-12-20: JD doan van, chuc danh, hoc van dang hoc, to mau tu chuc nang."""

from types import SimpleNamespace

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.text_tools.education_and_languages import school_level
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import _split_sentences
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
from cvmatch.stage1_prepare_documents.jd.jd_pipeline import build_jd_record
from cvmatch.stage4_explain.build_explanation import title_status
from cvmatch.stage4_explain.highlight_words import _content
from cvmatch.stage3_score_and_rank.criteria import Criterion
from cvmatch.stage3_score_and_rank.step3_criterion_status import _education
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Bullet, CvFacts, Education, Experience

DESC = ("Chúng tôi tìm Fresher Java Backend Developer làm việc toàn thời gian theo hình thức hybrid tại TP. "
        "Hồ Chí Minh để phát triển các dịch vụ backend cho nền tảng thương mại điện tử. Bạn sẽ xây dựng REST "
        "API bằng Spring Boot, làm việc với PostgreSQL, viết unit test, tham gia code review và phối hợp cùng "
        "frontend, QA, BA trong các sprint hai tuần. Đội ngũ có mentor giàu kinh nghiệm, tài liệu onboarding "
        "rõ ràng và lộ trình phát triển lên Junior, Middle theo năng lực thực tế.")


def test_sentence_split_keeps_abbreviations():
    assert _split_sentences("Làm việc tại TP. Hồ Chí Minh. Bạn sẽ code.") == [
        "Làm việc tại TP. Hồ Chí Minh.", "Bạn sẽ code."]
    assert _split_sentences("Dùng tool, e.g. Jira. Viết test.") == ["Dùng tool, e.g. Jira.", "Viết test."]


@pytest.fixture(scope="module")
def context(kb_mini):
    return CvContext.create(load_settings(), kb_mini, hmac_key="test")


def test_description_is_only_retrieval_text_not_criteria(context):
    """Doan "Mo ta cong viec" (description) khong sinh tieu chi, du viet the nao; chi vao van ban truy hoi."""
    record = build_jd_record({"jd_id": "p", "title": "Fresher Java Backend Developer", "description": DESC,
                           "responsibilities": ["Phát triển và bảo trì API backend"]}, context)
    texts = [c.text_raw for c in record.criteria if c.type == "responsibility"]
    assert texts == ["Phát triển và bảo trì API backend"]
    assert "description: Chúng tôi tìm Fresher" in record.query_text_v2


@pytest.mark.parametrize("school,level", [
    ("Posts and Telecommunications Institute of Technology (PTIT)", "bachelor"), ("Học viện Ngân hàng", "bachelor"),
    ("ĐH Kinh tế Quốc dân", "bachelor"), ("RMIT University Vietnam", "bachelor"), ("Cao đẳng FPT Polytechnic", "college"),
    ("Aptech", None), ("THPT Chu Văn An", None), (None, None),
])
def test_school_level_without_school_list(school, level):
    assert school_level(school) == level


class _Rel:
    def __call__(self, target, group):
        return 1.0 if target == group else 0.6 if {target, group} == {"Backend", "DevOps"} else 0.0


def _exp(group, kind="job"):
    return Experience(idx=0, kind=kind, period=None, role_group=group, title_raw=f"{group} Developer",
                      bullets=[Bullet("E0-b0", "Built APIs")])


def _title():
    return Criterion("T", "title_level", True, text_raw="Backend Developer",
                     fields={"target_groups": [{"group": "Backend", "conf": 1.0}]})


@pytest.mark.parametrize("group,kind,status", [
    ("Fullstack", "job", "met"), ("Backend", "project_personal", "met"), ("DevOps", "job", "partial"),
    ("Design", "job", "unknown"),
])
def test_title_status_from_role_groups(group, kind, status):
    st = title_status(_title(), [_exp(group, kind)], _Rel())
    assert st.status == status
    assert bool(st.evidence) == (status != "unknown")


def test_title_status_without_role_info_is_inconclusive():
    assert title_status(_title(), [_exp(None)], _Rel()) is None


def test_studying_at_known_university_is_partial_not_unknown():
    c = Criterion("E01", "education", True, text_raw="Tốt nghiệp đại học CNTT",
                  fields={"level": "bachelor", "majors": ["it"], "equivalent_months": None})
    facts = CvFacts(education=[Education(level=None, major_group="it", status="studying", school_tags=["ptit"],
                                         expected_end_ym="2026-06")])
    st = _education(c, facts, set(), _Rel(), "2026-12")
    assert st.status == "partial" and st.value["studying"] and st.value["level"] == "bachelor"
    facts.education[0].status = "graduated"
    assert _education(c, facts, set(), _Rel(), "2026-12").status == "met"


def test_function_words_are_not_highlighted():
    text = "Built REST APIs with Java and save"
    assert not _content(text, 16, 20)          # with
    assert not _content(text, 26, 29)          # and
    assert _content(text, 21, 25)              # Java
