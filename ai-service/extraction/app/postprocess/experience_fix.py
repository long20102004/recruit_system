"""Repair mixed company/title fields and project entries in experience."""

from __future__ import annotations

import re
from typing import Any

from rapidfuzz.fuzz import token_set_ratio

from app.postprocess.text_match import normalize

_TITLE = re.compile(
    r"\b(intern|thuc tap sinh|developer|engineer|tester|nhan vien|cong tac vien|"
    r"lap trinh vien|ky su|chuyen vien|truong nhom|leader|manager|designer|"
    r"analyst|support|programmer|architect|consultant)\b"
)
_ORG = re.compile(
    r"\b(cong ty|cty|company|corp|corporation|jsc|ltd|llc|inc|group|tap doan|"
    r"university|dai hoc|truong|academy|hoc vien|bank|ngan hang|software|"
    r"technology|technologies|solutions?|studio|agency|lab|vien|trung tam|"
    r"center|centre|benh vien|hospital)\b|\bco\."
)
_PROJECT = re.compile(
    r"\b(project|du an|do an|platform|app|application|website|web app|"
    r"system|he thong|clone|game|bot|tool)\b"
)
_DELIMITER = re.compile(r",| - | \| ")
_DASH_DESCRIPTION = re.compile(r"\S\s*[—–]\s*\S")


def has_organization_marker(company: str) -> bool:
    return bool(_ORG.search(normalize(company)))


def fix_experience(profile: dict[str, Any], stats: Any) -> dict[str, Any]:
    """Operate on the normalized, grounded profile before date and cleanup passes."""
    projects = profile["personal_projects"]
    kept = []
    for exp in profile["experience"]:
        company = exp.get("company")
        if not isinstance(company, str) or not company.strip():
            kept.append(exp)
            continue

        if not exp.get("job_title"):
            delimiters = list(_DELIMITER.finditer(company))
            if delimiters:
                delimiter = delimiters[-1]
                before, after = company[:delimiter.start()].strip(), company[delimiter.end():].strip()
                if before and after and _TITLE.search(normalize(after)):
                    company = exp["company"] = before
                    exp["job_title"] = after
                    stats.experience_title_split += 1

        company_norm = normalize(company)
        matching_project = next(
            (project for project in projects
             if project.get("name") and token_set_ratio(company_norm, normalize(project["name"])) >= 90),
            None,
        )
        is_project = matching_project is not None or _PROJECT.search(company_norm) or _DASH_DESCRIPTION.search(company)
        if has_organization_marker(company) or not is_project:
            kept.append(exp)
            continue

        if matching_project is not None:
            if not matching_project.get("role"):
                matching_project["role"] = exp.get("job_title")
            if not matching_project.get("description"):
                matching_project["description"] = exp.get("description", [])
            # Preserve the legacy counter for exact project-name removals.
            if company_norm == normalize(matching_project["name"]):
                stats.experience_removed_project += 1
        else:
            projects.append({
                "name": company,
                "role": exp.get("job_title"),
                "team_size": None,
                "start_date": exp.get("start_date"),
                "end_date": exp.get("end_date"),
                "github_url": None,
                "description": exp.get("description", []),
                "tech_stack": [],
            })
        stats.experience_moved_to_project += 1

    profile["experience"] = kept
    return profile
