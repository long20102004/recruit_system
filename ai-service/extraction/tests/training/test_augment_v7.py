"""Tests for v7 augmentation using entirely synthetic CVs."""

import copy
import random
import re
import unicodedata

import pytest

from training.augment_v7 import _drop, _layout, _proper_name, _swap, make_variant
from training.label_check import schema_errors, ungrounded


def sample():
    text = (
        "Alice Example\nalice@example.test\n+12025550123\nhttps://github.com/alicefake\n"
        "EXPERIENCE\nAcme Fiction\nEngineer\n- Built Acme Fiction tools\n"
        "EDUCATION\nImaginary College\n2020\n"
        "PROJECTS\nStar - Widget\n- Built Star - Widget\n"
        "CERTIFICATES\nFake Certificate\n"
        "AWARDS\nPaper Prize\n"
        "LANGUAGES\nEnglish\n"
        "SKILLS\nPython\n"
    )
    label = {
        "personal_info": {"full_name": "Alice Example", "email": "alice@example.test",
                          "phone": "+12025550123", "github_url": "https://github.com/alicefake"},
        "objective": None,
        "education": [{"school": "Imaginary College", "major": None, "start_year": 2020,
                       "end_year": None, "gpa": None}],
        "experience": [{"company": "Acme Fiction", "job_title": "Engineer", "start_date": None,
                        "end_date": None, "description": ["Built Acme Fiction tools"]}],
        "personal_projects": [{"name": "Star - Widget", "role": None, "team_size": None,
                               "start_date": None, "end_date": None, "github_url": None,
                               "description": ["Built Star - Widget"], "tech_stack": []}],
        "skills": ["Python"], "certificates": ["Fake Certificate"], "honours": ["Paper Prize"],
        "languages": [{"language": "English", "note": None}],
    }
    return text, label


def find_kind(text, label, kind, forbidden=frozenset()):
    for seed in range(100):
        result = make_variant(text, label, random.Random(seed), forbidden)
        if result and result[2] == kind:
            return result
    pytest.fail(f"no {kind} variant")


@pytest.mark.parametrize("kind", ["swap", "drop", "layout"])
def test_variants(kind):
    text, label = sample()
    before = copy.deepcopy(label)
    new_text, new_label, _ = find_kind(text, label, kind)
    assert label == before
    assert new_text != text
    assert schema_errors(new_label) == []
    assert len(ungrounded(new_text, new_label)) <= len(ungrounded(text, label))
    if kind == "layout":
        assert new_label == label


def test_swap_all_occurrences_and_forbidden():
    text, label = sample()
    # Restrict candidates to the company so its description must also be changed.
    label["personal_info"] = dict.fromkeys(label["personal_info"])
    label["education"] = []
    label["personal_projects"] = []
    first = find_kind(text, label, "swap")
    replacement = first[1]["experience"][0]["company"]
    second = find_kind(text, label, "swap", {replacement.upper()})
    new_text, new_label, _ = second
    replacement = new_label["experience"][0]["company"]
    assert replacement.casefold() != first[1]["experience"][0]["company"].casefold()
    assert "Acme Fiction" not in new_text
    assert new_text.count(replacement) == 2
    assert new_label["experience"][0]["description"] == [f"Built {replacement} tools"]


def test_swap_all_entities_with_realistic_formats():
    text, label = sample()
    text = text.replace("+12025550123", "091 234 5678")
    label["personal_info"]["phone"] = "091 234 5678"
    new_text, new_label, _ = find_kind(text, label, "swap")
    old_values = list(label["personal_info"].values()) + [
        label["education"][0]["school"], label["experience"][0]["company"],
        label["personal_projects"][0]["name"]]
    new_values = list(new_label["personal_info"].values()) + [
        new_label["education"][0]["school"], new_label["experience"][0]["company"],
        new_label["personal_projects"][0]["name"]]
    for old, new in zip(old_values, new_values):
        assert old != new and old not in new_text and new in new_text
    assert re.fullmatch(r"[a-z]+\d+@gmail\.com", new_label["personal_info"]["email"])
    assert re.fullmatch(r"0[35789]\d \d{3} \d{4}", new_label["personal_info"]["phone"])
    assert new_label["education"][0]["school"].endswith(" College")
    assert new_label["personal_info"]["github_url"].startswith("https://github.com/")


@pytest.mark.parametrize(("kind", "value", "preserved"), [
    ("name", "FictionMind - AI Document Q&A Platform", " - AI Document Q&A Platform"),
    ("school", "Ho Chỉ Minh City University of Technology", "City University of Technology"),
    ("school", unicodedata.normalize("NFD", "Trường Cao đẳng nghề Việt Nam - Singapore"),
     unicodedata.normalize("NFD", "Trường Cao đẳng nghề Việt Nam - ")),
    ("company", "Trường Cao đẳng nghề Việt Nam - Singapore", "Trường Cao đẳng nghề Việt Nam - "),
    ("school", "Công ty Fiction", "Công ty "),
])
def test_swap_preserves_tokens_and_common_words(kind, value, preserved):
    text, label = sample()
    label["personal_info"] = dict.fromkeys(label["personal_info"])
    label["experience"] = []
    label["education"] = []
    label["personal_projects"] = []
    if kind == "name":
        label["personal_projects"] = [{"name": value}]
    elif kind == "company":
        label["experience"] = [{"company": value}]
    else:
        label["education"] = [{"school": value}]
    text = f"EDUCATION\n{value}\n"
    first = next(_swap(text, label, random.Random(23), set()))
    assert first == next(_swap(text, label, random.Random(23), set()))
    new_text, new_label = first
    new = (new_label["personal_projects"][0]["name"] if kind == "name"
           else new_label["experience"][0]["company"] if kind == "company"
           else new_label["education"][0]["school"])
    assert preserved in new
    assert len(value.split()) == len(new.split())
    assert new in new_text and new != value


@pytest.mark.parametrize("separator", [" - ", " – ", " | ", ":"])
def test_project_swap_requires_separator(separator):
    description = "Animal Species Classification System"
    rng = random.Random(3)
    assert _proper_name(description, "name", rng, set(), description) is None
    value = f"FictionBrand{separator}{description}"
    result = _proper_name(value, "name", rng, set(), value)
    assert result != value
    assert result.endswith(separator + description)


def test_swap_skips_project_without_separator():
    _, label = sample()
    label["personal_info"] = dict.fromkeys(label["personal_info"])
    label["experience"] = []
    label["education"] = []
    value = "Animal Species Classification System"
    label["personal_projects"] = [{"name": value}]
    assert list(_swap(value, label, random.Random(3), set())) == []


def test_proper_name_case_punctuation_and_noop():
    value = "ALPHA Beta gamma, school!"
    result = _proper_name(value, "company", random.Random(3), set(), value)
    assert re.fullmatch(r"[A-Z]+ [A-Z][a-z]+ [a-z]+, school!", result)
    assert len(set(result.split()[:3])) == 3
    assert _proper_name("online platform", "name", random.Random(3), set(), "") is None
    assert _proper_name("School: unchanged Description", "name", random.Random(3), set(), "") is None


def test_layout_changes_headings_and_all_bullets():
    text, label = sample()
    new_text, new_label = next(_layout(text, label, random.Random(1)))
    assert "KINH NGHIỆM LÀM VIỆC" in new_text
    assert "HỌC VẤN" in new_text
    assert "- Built" not in new_text
    assert sum(new_text.count(c + " Built") for c in "•*●") == 2
    assert new_label == label


def test_drop_section_clears_corresponding_field():
    text, label = sample()
    label["personal_info"] = dict.fromkeys(label["personal_info"])
    label["experience"] = []
    label["personal_projects"] = []
    label["honours"] = []
    label["languages"] = []
    new_text, new_label, _ = find_kind(text, label, "drop")
    assert new_label["certificates"] == []
    assert "Fake Certificate" not in new_text


@pytest.mark.parametrize(("section", "field", "value"), [
    ("experience", "company", "Công ty Đám Mây"),
    ("experience", "job_title", "Kỹ sư phần mềm"),
    ("personal_projects", "name", "Dự án Đèn Sao"),
    ("personal_projects", "github_url", "https://github.com/fiction/star"),
    ("certificates", None, "Chứng chỉ Mẫu"),
    ("honours", None, "Giải thưởng Mẫu"),
    ("languages", "language", "Tiếng Anh"),
    ("personal_info", "email", "fiction@example.test"),
])
def test_drop_rejects_anchor_repeated_in_summary(section, field, value):
    text, label = sample()
    if section == "personal_info":
        old = label[section][field]
        label[section][field] = value
    elif field is None:
        old = label[section][0]
        label[section][0] = value
    else:
        old = label[section][0][field]
        label[section][0][field] = value
    if old:
        text = text.replace(old, value)
    else:
        text = text.replace("PROJECTS\n", f"PROJECTS\n{value}\n")
    repeated = " \t".join(
        "".join(c for c in unicodedata.normalize("NFD", value.replace("Đ", "D").replace("đ", "d"))
                if unicodedata.category(c) != "Mn").upper().split()
    )
    text += f"SUMMARY\nPreviously worked with {repeated}\n"
    before = copy.deepcopy(label)
    variants = list(_drop(text, label, random.Random(3)))
    assert variants  # Other safe candidates are still available.
    for _, changed in variants:
        if section == "personal_info":
            assert changed[section][field] == value
        else:
            assert changed[section] == label[section]
    assert label == before
    for seed in range(20):
        result = make_variant(text, label, random.Random(seed))
        if result and result[2] == "drop":
            if section == "personal_info":
                assert result[1][section][field] == value
            else:
                assert result[1][section] == label[section]


@pytest.mark.parametrize("company", ["Acme Fiction", "AI", "Đỗ"])
def test_drop_allows_safe_section_and_ignores_short_anchors(company):
    text, label = sample()
    text = text.replace("Acme Fiction", company)
    label["experience"][0]["company"] = company
    label["experience"][0]["job_title"] = "QA"
    label["experience"][0]["start_date"] = "2024"
    label["experience"][0]["description"] = ["Python tools"]
    text = text.replace("Engineer\n", "QA\n2024\nPython tools\n")
    # Non-anchors may repeat. Short company/title anchors must not block.
    text += "SUMMARY\nQA using Python tools in 2024\n"
    if company != "Acme Fiction":
        text += f"{company}\n"
    variants = list(_drop(text, label, random.Random(3)))
    dropped = [(new_text, changed) for new_text, changed in variants
               if changed["experience"] == []]
    assert len(dropped) == 1
    new_text, changed = dropped[0]
    assert "EXPERIENCE\n" not in new_text
    assert "Python tools" in new_text
    assert changed["skills"] == label["skills"]


def test_deterministic_and_noop():
    text, label = sample()
    assert make_variant(text, label, random.Random(12)) == make_variant(text, label, random.Random(12))
    empty = copy.deepcopy(label)
    empty["personal_info"] = dict.fromkeys(empty["personal_info"])
    for key in ("education", "experience", "personal_projects", "skills", "certificates", "honours", "languages"):
        empty[key] = []
    assert make_variant("plain text", empty, random.Random(0)) is None


def test_schema_and_grounding():
    text, label = sample()
    assert not schema_errors(label)
    assert not ungrounded(text, label)
    label["education"][0]["start_year"] = True
    label["skills"] = [123]
    label["experience"][0]["description"] = "wrong"
    assert len(schema_errors(label)) == 3
    label["experience"][0]["description"] = []
    label["skills"] = ["• PY THON", "absent"]
    assert len(ungrounded(text, label)) == 1
    label["education"][0] = {"major": None}
    assert schema_errors(label)
