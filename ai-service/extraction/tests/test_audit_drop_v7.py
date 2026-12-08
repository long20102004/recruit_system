from training.audit_drop_v7 import (
    add_review, boundary_present, detect_leaks, experience_evidence,
    interleaved_company_evidence, kind, missing_languages, present, safe_leak,
)
import pytest


def test_fold_accents_case_and_whitespace():
    assert present("CÔNG TY ĐẠI\nVIỆT", "Công ty Đại Việt")
    assert present("English", "• English")
    assert not present("Công ty A", "")
    assert not present("Công ty A", None)
    assert not present("Company Beta", "Company Alpha")


def test_removed_company_and_job_title_leak():
    old = {"experience": [{"company": "Đại Việt", "job_title": "Engineer"}]}
    new = {"experience": []}
    hits = detect_leaks("DAI VIET — Engineer", old, new)
    assert {hit["path"] for hit in hits} == {
        "experience[0].company", "experience[0].job_title",
    }
    assert all(hit["boundary_match"] for hit in hits)
    assert not detect_leaks("EDUCATION\nCollege", old, new)
    assert old["experience"]  # No mutation.


def test_retained_values_and_duplicates_are_not_reported():
    old = {"languages": [{"language": "English"}, {"language": "English"}]}
    assert not detect_leaks("English", old, old)
    assert len(detect_leaks("English", old, {"languages": []})) == 1


def test_partial_removal_and_cross_section_repetition():
    old = {"languages": [{"language": "English"}, {"language": "Japanese"}],
           "skills": ["English"]}
    new = {"languages": [{"language": "Japanese"}], "skills": ["English"]}
    hits = detect_leaks("Skills: English\nJapanese", old, new)
    assert [hit["value"] for hit in hits] == ["English"]


def test_substrings_are_flagged_not_silently_confirmed():
    assert present("hotmail", "TMA")
    assert not boundary_present("hotmail", "TMA")
    assert boundary_present("TMA Solutions", "TMA")


def test_private_values_are_not_exported():
    hit = {"section": "personal_info", "path": "personal_info.email",
           "value": "example@example.invalid", "boundary_match": True}
    redacted = safe_leak(hit)
    assert "value" not in redacted and redacted["redacted"]
    assert len(redacted["value_sha256"]) == 64


def test_kind_supports_legacy_source():
    assert kind({"source": "real_aug:drop"}) == "drop"
    assert kind({"source": "aug", "aug_kind": "recombine"}) == "recombine"
    assert kind({"source": "real"}) == "real"


def test_experience_range_is_scoped():
    text = ("EDUCATION\n2018 - 2022\nWORK EXPERIENCE\n"
            "Company A 01/2022 – Present\nCompany B 02/2020 - 12/2021\n"
            "PROJECTS\n2019 - 2020")
    evidence = experience_evidence(text)
    assert evidence["date_range_count"] == 2
    assert evidence["heading_lines"] == [3]


def test_languages_aliases_and_certificate_candidates():
    assert missing_languages("Tiếng Anh; Japanese; TOEIC 800", {
        "languages": [{"language": "English"}],
    }) == ["Japanese"]
    assert missing_languages("IELTS 7.0 / JLPT N2", {"languages": []}) == [
        "English", "Japanese",
    ]
    assert missing_languages("Java JavaScript SQL", {"languages": []}) == []


def test_recombine_cross_section_language_residual():
    donor = {"experience": [{"company": "Company A"}],
             "languages": [{"language": "English"}]}
    merged = {"experience": [{"company": "Company A"}, {"company": "Company B"}],
              "languages": []}
    hits = detect_leaks("Company A\nWorked with clients in English", donor, merged)
    assert [(hit["section"], hit["value"]) for hit in hits] == [("languages", "English")]
    # Literal language occurrence alone still needs proficiency/context review.
    assert missing_languages("Japanese localization", {"languages": []}) == ["Japanese"]


def test_month_names_and_vietnamese_present_ranges():
    evidence = experience_evidence(
        "EXPERIENCE\nJan 2024 - March 2025\n01/02/2025 – Hiện tại\n"
        "Company C\n03/2025\n06/2024"
    )
    assert evidence["date_range_count"] == 2


def test_layout_proxy_requires_two_companies_straddling_skills():
    row = {"input": "EXPERIENCE\nAlpha Ltd\nSKILLS\nPython\nBeta Ltd",
           "output": {"experience": [{"company": "Alpha Ltd"}, {"company": "Beta Ltd"}]}}
    assert interleaved_company_evidence(row) == [3]
    row["output"]["experience"][1]["company"] = "Alpha Ltd"
    assert interleaved_company_evidence(row) == []


def test_review_rejects_unreviewed_source():
    with pytest.raises(ValueError, match="hashes changed"):
        add_review({"sources": {"train": {"sha256": "changed"}}})
