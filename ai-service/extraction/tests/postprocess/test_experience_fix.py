"""Synthetic regression tests for experience repair."""

import pytest

from app.postprocess.pipeline import postprocess


@pytest.mark.parametrize("company,expected_company,title", [
    ("Công ty ABC, Thực tập sinh", "Công ty ABC", "Thực tập sinh"),
    ("Acme - Senior ENGINEER", "Acme", "Senior ENGINEER"),
    ("Acme, Hà Nội | Lập trình viên", "Acme, Hà Nội", "Lập trình viên"),
])
def test_split_title(company, expected_company, title):
    result, stats = postprocess({"experience": [{"company": company}]}, company)
    assert result["experience"][0]["company"] == expected_company
    assert result["experience"][0]["job_title"] == title
    assert stats.experience_title_split == 1


@pytest.mark.parametrize("company,title", [
    ("Acme, Hà Nội", None),
    ("Acme, Developer", "Manager"),
    (", Developer", None),
])
def test_no_split(company, title):
    result, stats = postprocess({"experience": [{"company": company, "job_title": title}]}, "")
    assert result["experience"][0]["company"] == company
    assert result["experience"][0]["job_title"] == title
    assert stats.experience_title_split == 0


@pytest.mark.parametrize("company", [
    "FPT Software", "VNG Corporation",
    "ABC Technology Project", "Trường Đại học ABC", "ABC Lab Website",
])
def test_organizations_not_moved_even_if_project_matches(company):
    # A school needs a staff title to pass the existing grounding type check.
    raw = {"experience": [{"company": company, "job_title": "Nhân viên"}],
           "personal_projects": [{"name": company}]}
    result, stats = postprocess(raw, f"{company} Nhân viên")
    assert len(result["experience"]) == 1
    assert stats.experience_moved_to_project == 0


@pytest.mark.parametrize("company", ["Shopee", "Viettel"])
def test_unmarked_company_without_project_signal_is_kept(company):
    result, stats = postprocess({"experience": [{"company": company}]}, company)
    assert result["experience"][0]["company"] == company
    assert stats.experience_moved_to_project == 0


def test_move_project_preserves_schema_and_dates():
    company = "Ứng dụng đặt vé — Website bán vé"
    raw = {"experience": [{"company": company, "job_title": "Developer",
                           "start_date": "2024", "end_date": "2023",
                           "description": ["Xây dựng trang đặt vé"]}]}
    result, stats = postprocess(raw, f"{company}\nDeveloper")
    assert result["experience"] == []
    assert result["personal_projects"] == [{
        "name": company, "role": "Developer", "team_size": None,
        "start_date": "2023", "end_date": "2024", "github_url": None,
        "description": ["Xây dựng trang đặt vé"], "tech_stack": [],
    }]
    assert stats.experience_moved_to_project == 1
    assert stats.dates_swapped == 1


@pytest.mark.parametrize("company", ["Dự án đặt vé", "Đặt vé – Mua vé", "Booking platform"])
def test_project_markers(company):
    result, stats = postprocess({"experience": [{"company": company}]}, company)
    assert result["experience"] == []
    assert result["personal_projects"][0]["name"] == company
    assert stats.experience_moved_to_project == 1


def test_matching_project_enriched_without_overwriting():
    raw = {
        "experience": [{"company": "Alpha Booking", "job_title": "Developer",
                        "description": ["New detail"]}],
        "personal_projects": [{"name": "Booking Alpha", "description": ["Existing detail"]}],
    }
    result, stats = postprocess(raw, "Alpha Booking Developer\nBooking Alpha")
    assert result["experience"] == []
    assert len(result["personal_projects"]) == 1
    assert result["personal_projects"][0]["role"] == "Developer"
    assert result["personal_projects"][0]["description"] == ["Existing detail"]
    assert stats.experience_moved_to_project == 1


def test_exact_project_enriched_and_legacy_counter():
    raw = {"experience": [{"company": "Alpha", "job_title": "Tester", "description": ["Detail"]}],
           "personal_projects": [{"name": "Alpha"}]}
    result, stats = postprocess(raw, "Alpha Tester")
    assert result["personal_projects"][0]["description"] == ["Detail"]
    assert result["personal_projects"][0]["role"] == "Tester"
    assert stats.experience_removed_project == stats.experience_moved_to_project == 1


def test_ungrounded_project_not_created():
    result, stats = postprocess({"experience": [{"company": "Imaginary Project"}]}, "Unrelated text")
    assert result["personal_projects"] == []
    assert stats.experience_moved_to_project == 0
