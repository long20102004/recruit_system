"""Phần việc của tin chỉ kèm câu gần nhất, không kết luận; yêu cầu "có dự án" kiểm bằng mục Dự án của CV."""

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Bullet, Experience
from cvmatch.stage3_score_and_rank.step3_responsibility_status import SpanMeta
from cvmatch.stage4_explain.build_explanation import criterion_rows
from cvmatch.stage4_explain.for_candidate import build_candidate_analysis
from cvmatch.stage4_explain.for_hr import build_hr_explanation
from cvmatch.stage4_explain.project_requirement import asks_only_for_project, project_status

TASK = Criterion("R1", "responsibility", True, text_raw="Phát triển và bảo trì API backend")
SPANS = {"P0-b0": SpanMeta("P0-b0", "Xây dựng REST API cho hệ thống bán hàng.", False)}


class _Scores:
    def __init__(self, recall):
        import numpy as np
        self.best = {"R1": {"span_id": "P0-b0", "R": recall, "P": recall, "F1": recall}}
        self.P, self.span_ids = np.array([[0.1]]), ["P0-b0"]


@pytest.mark.parametrize("text", [
    "Có dự án cá nhân hoặc đồ án backend là lợi thế", "Có dự án cá nhân", "Đã có đồ án tốt nghiệp liên quan",
    "Personal or academic projects are a plus", "Ưu tiên ứng viên có đồ án web"])
def test_requirement_that_only_asks_for_a_project(text):
    assert asks_only_for_project(text)


@pytest.mark.parametrize("text", [
    "Có kinh nghiệm thực tế với các hệ thống nghiệp vụ: CRM, ERP (dù là project cá nhân hoặc đồ án) là một lợi thế",
    "Có ít nhất 2 năm kinh nghiệm quản lý dự án", "Phát triển và bảo trì API backend", "Có kinh nghiệm dự án thực tế",
    "Đã tiếp xúc với Go (qua khóa học, dự án cá nhân, hoặc bài tập)"])
def test_requirement_that_asks_for_something_else(text):
    assert not asks_only_for_project(text)


def test_skill_names_do_not_count_as_extra_conditions():
    text = "Có đồ án sử dụng React Native hoặc Vue"
    assert not asks_only_for_project(text) and asks_only_for_project(text, ["React Native", "Vue"])


def _project(idx, name, group=None, tech=()):
    return Experience(idx, "project_personal", None, group, title_raw=name, tech_concepts=list(tech),
                      bullets=[Bullet(f"P{idx}-b0", "câu")])


def _status(experiences, concepts=()):
    c = Criterion("R1", "responsibility", False, text_raw="Có dự án cá nhân", object_concepts=list(concepts))
    return project_status(c, experiences, lambda e: e.role_group == "Backend", str)


def test_project_status_uses_the_project_section():
    shop, art = _project(0, "Shop", "Backend", ["S1"]), _project(1, "Tranh", "Design")
    job = Experience(2, "job", None, "Backend", title_raw="Java Developer")
    met = _status([shop, art, job])
    assert (met.status, met.value["projects"], met.evidence) == ("met", ["Shop"], [{"span_id": "P0-b0"}])
    assert _status([art]).status == "partial" and _status([art]).value["projects"] == ["Tranh"]
    assert _status([job]).status == "unknown"              # đi làm không phải là dự án cá nhân
    assert _status([shop, art], ["S1"]).value["projects"] == ["Shop"]
    assert _status([shop, art], ["S9"]).status == "partial"
    assert project_status(TASK, [shop], lambda e: True, str) is None


@pytest.mark.parametrize("recall,shown", [(0.95, True), (0.72, True), (0.70, False)])
def test_task_shows_the_nearest_sentence_even_when_status_is_unknown(recall, shown):
    statuses = {"R1": CriterionStatus("R1", "unknown", {"R": recall})}
    row, = criterion_rows(load_settings(), [TASK], statuses, SPANS, scores=_Scores(recall))
    assert row["status"] == "unknown" and [e["span_id"] for e in row["evidence"]] == (["P0-b0"] if shown else [])
    assert row["uncovered_jd_terms"] == []


@pytest.mark.parametrize("state", ["met", "partial", "unknown"])
def test_text_gives_the_sentence_without_a_verdict(state):
    evidence = [{"span_id": "P0-b0"}] if state != "unknown" else []
    args = ([TASK], {"R1": CriterionStatus("R1", state, {"R": 0.8}, evidence)}, SPANS)
    kwargs = dict(settings=load_settings(), scores=_Scores(0.8))
    candidate, hr = build_candidate_analysis(*args, **kwargs), build_hr_explanation(*args, **kwargs)
    for text in (candidate["text"], hr["text"]):
        assert "câu gần nhất" in text and "Xây dựng REST API" in text
        assert "đáp ứng" not in text and "chưa nhắc tới" not in text.lower() and "chưa thấy" not in text.lower()
    assert candidate["sections"]["off_topic"] == []        # câu đang được dẫn thì không khuyên rút gọn


def test_task_without_a_near_sentence_is_worded_softly():
    out = build_candidate_analysis([TASK], {}, SPANS, settings=load_settings(), scores=_Scores(0.5))
    assert "Phần việc chưa tìm thấy câu tương ứng rõ ràng trong CV" in out["text"]
