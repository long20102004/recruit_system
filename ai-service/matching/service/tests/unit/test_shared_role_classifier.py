from types import SimpleNamespace

import pytest

from cvmatch.shared.knowledge_base.role_classifier import (
    RoleClassifier,
    clean_title,
    make_consistent,
)


@pytest.fixture
def classifier(lookup):
    return RoleClassifier(
        lookup=lookup,
        extra_titles={"kiểm thử viên": "QA", "java be": "Backend", "angular fe": "Frontend"},
        generic_titles=frozenset({"developer", "lap trinh vien", "software engineer"}),
        skill_votes={"S1": {"Backend": 0.8}, "S2": {"Backend": 0.7},
                     "S3": {"Frontend": 0.8}, "S4": {"QA": 0.2}},
        skill_min_votes=1.0,
    )


def test_clean_title_normalizes_hyphen_and_parentheses():
    assert clean_title("Java-Developer (Remote)") == "java developer"


def test_by_title_uses_kb_rule(classifier):
    decision = classifier.by_title("Java Developer")
    assert (decision.group, decision.source, decision.generic) == ("Backend", "rule", False)


def test_by_title_matches_extra_title_without_diacritics(classifier):
    decision = classifier.by_title("Kiem thu vien")
    assert (decision.group, decision.source) == ("QA", "rule")


@pytest.mark.parametrize("title", ["Developer", "", None])
def test_by_title_marks_generic_or_empty(classifier, title):
    decision = classifier.by_title(title)
    assert decision.group is None
    assert decision.generic is True


def test_by_title_merges_multiple_roles(classifier):
    decision = classifier.by_title("Java BE, Angular FE")
    assert (decision.group, decision.source) == ("Fullstack", "rule")


def test_by_skills_returns_winning_group(classifier):
    decision = classifier.by_skills(["S1", "S2"])
    assert (decision.group, decision.source) == ("Backend", "skills")


def test_by_skills_rejects_insufficient_votes(classifier):
    decision = classifier.by_skills(["S4"])
    assert decision.group is None


def test_by_skills_merges_close_backend_and_frontend(classifier):
    classifier.skill_votes = {"S1": {"Backend": 1.0}, "S2": {"Frontend": 0.9}}
    classifier.skill_min_share = 0.6
    decision = classifier.by_skills(["S1", "S2"])
    assert (decision.group, decision.source) == ("Fullstack", "skills")


def test_make_consistent_prefers_rule_for_same_title(classifier):
    rule = SimpleNamespace(role_group="Backend", role_group_conf=1.0, role_group_src="rule")
    skills = SimpleNamespace(role_group="QA", role_group_conf=0.8, role_group_src="skills")
    make_consistent([("Java Developer", rule), ("java developer", skills)])
    assert (skills.role_group, skills.role_group_src) == ("Backend", "rule")


def test_make_consistent_keeps_different_titles_separate():
    first = SimpleNamespace(role_group="Backend", role_group_conf=1.0, role_group_src="rule")
    second = SimpleNamespace(role_group="QA", role_group_conf=0.8, role_group_src="skills")
    make_consistent([("Java Developer", first), ("QA Engineer", second)])
    assert (first.role_group, second.role_group) == ("Backend", "QA")


@pytest.mark.parametrize("encoder", [None, SimpleNamespace(key=lambda: "fake-test")])
def test_by_similar_titles_skips_missing_or_fake_encoder(classifier, encoder):
    decisions = classifier.by_similar_titles(["unknown title", "another title"], encoder)
    assert [(d.group, d.source) for d in decisions] == [(None, None), (None, None)]
