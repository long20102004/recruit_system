"""Lỗi tìm thấy khi chấm 20 CV Mobile thật với tin "Lập Trình Viên Flutter Fresher" (plan K, vòng 7). Không DB, không GPU."""

from types import SimpleNamespace

import numpy as np
import pytest

from test_real_cv_fixes import assess, context, ids, jd, of_type, react_years  # noqa: F401 - fixture dùng lại
from cvmatch.shared.knowledge_base import role_group_by_embedding
from cvmatch.shared.text_tools.word_lists import with_slash_parts
from cvmatch.shared.work_timeline import Period
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.step08_annotate_for_matching import _roles_from_centroids
from cvmatch.stage3_score_and_rank.criteria import Criterion
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Bullet, CvFacts, Experience, SkillEvidence
from cvmatch.stage4_explain.build_explanation import title_status
from cvmatch.stage4_explain.load_saved_result import _missing_title_skill


@pytest.mark.parametrize(("text", "expected"), [
    ("State: Bloc/Provider, GetX", "State: Bloc/Provider, GetX . Bloc Provider,"),
    ("CI/CD", "CI/CD . CI CD"),
    ("https://a.b/c và React", "https://a.b/c và React"),
    ("không có dấu", "không có dấu"),
])
def test_slash_joined_names_are_searchable_one_by_one(text, expected):
    assert with_slash_parts(text) == expected


def _job(idx, title, tech=(), start="2022-01", end="2022-12"):
    return Experience(idx, "job", Period(start, end), "Frontend", title_raw=title, tech_concepts=list(tech))


def test_silent_same_role_job_makes_the_duration_unclear(context, ids):  # noqa: F811
    title = Criterion("T", "title_level", True, text_raw="Frontend Developer",
                      fields={"target_groups": [{"group": "Frontend"}], "level": 2})
    knows = [SkillEvidence(ids["react"], 0.6, "skills")]

    def status(job, skills=knows):
        need = react_years(ids, 12)
        return assess(context, CvFacts(experiences=[job], skill_evidence=skills), title, need)["XS01"].status

    assert status(_job(0, "Frontend Developer")) == "unknown"                       # không ghi đã dùng gì
    assert status(_job(0, "Frontend Developer", [ids["vue.js"]])) != "met"          # ghi rõ dùng công nghệ khác
    assert status(_job(0, "Frontend Developer"), skills=[]) == "not_met"            # CV không hề có kỹ năng


@pytest.mark.parametrize(("line", "parts"), [
    ("Đánh giá code base giúp tăng hiệu suất, khả năng bảo trì, nâng cấp và khả năng tái sử dụng của ứng dụng.", 1),
    ("Điều phối buổi nghiệm thu giữa kỹ thuật, thiết kế và nhóm khách hàng beta nhằm thu thập phản hồi.", 1),
    ("Xây dựng ứng dụng mobile, nâng cấp và bảo trì hệ thống cũ", 2),
])
def test_noun_in_a_list_is_not_a_new_task(context, line, parts):  # noqa: F811
    rows = of_type(jd(context, responsibilities=[line]), "responsibility")
    assert len(rows) == parts, [r.text_raw for r in rows]


@pytest.mark.parametrize(("project_title", "guess", "expected"), [
    ("iOS Developer", "Backend", None),        # CV ghi rõ nghề Mobile, mô tả đoán ra Backend -> để "chưa rõ"
    ("iOS Developer", "Mobile", "Mobile"),
    ("Backend Developer", "Fullstack", "Fullstack"),     # hai nghề gần nhau thì không coi là trái
])
def test_untitled_job_does_not_contradict_stated_titles(context, monkeypatch, project_title, guess, expected):  # noqa: F811
    groups = ["Backend", "Mobile", "Fullstack"]
    row = np.array([[1.0 if g == guess else 0.0 for g in groups]])
    monkeypatch.setattr(role_group_by_embedding, "load_centroids",
                        lambda *a: SimpleNamespace(groups=groups, min_cos=0.5, scores=lambda dense: row))
    record = build_cv_record({"full_name": "A", "experience": [
        {"company": "FPT", "job_title": None, "description": ["Tham gia xây dựng ứng dụng chăm sóc khách hàng"]}],
        "personal_projects": [{"name": "App", "role": project_title, "description": ["Làm màn hình"]}]}, context)
    job = next(e for e in record.experiences if e.kind == "job")
    project = next(e for e in record.experiences if e.kind != "job")
    project.role_group, project.role_group_src = ("Mobile" if "iOS" in project_title else "Backend"), "rule"
    job.role_group = None
    encoder = SimpleNamespace(key=lambda: "k", encode=lambda texts, max_tokens: SimpleNamespace(dense=np.zeros((1, 2))))
    _roles_from_centroids([record], encoder, context)
    assert job.role_group == expected


def test_title_row_is_partial_when_the_named_technology_is_missing(context, ids):  # noqa: F811
    title = Criterion("T", "title_level", True, text_raw="Lập trình viên React", object_concepts=[ids["react"]],
                      fields={"target_groups": [{"group": "Frontend"}]})
    matcher = context.matcher
    vue, react = ([SkillEvidence(ids[n], 0.6, "skills")] for n in ("vue.js", "react"))
    missing = _missing_title_skill(title, vue, matcher)
    assert missing == matcher.snapshot.skills[ids["react"]].name
    assert _missing_title_skill(title, react, matcher) is None
    jobs = [Experience(0, "job", Period("2022-01", "2022-12"), "Frontend", title_raw="Frontend Developer",
                       bullets=[Bullet("E0-b0")])]
    same = lambda a, b: float(a == b)  # noqa: E731
    assert title_status(title, jobs, same).status == "met"
    partial = title_status(title, jobs, same, missing)
    assert (partial.status, partial.value["missing_skill"]) == ("partial", missing)
