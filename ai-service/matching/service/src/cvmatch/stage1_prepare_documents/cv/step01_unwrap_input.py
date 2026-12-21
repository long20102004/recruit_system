"""Doi ten truong tu schema THAT cua CV JSON sang schema noi bo (thiet ke 04, cau hoi Q-1).

Ten truong trong thiet ke la gia dinh. Khi co schema that chi can sua cac bang anh xa duoi day,
logic A1-A11 giu nguyen. Ten khong co trong bang duoc giu nguyen.

Schema that cua Module 1 (`ai-service/extraction`, `app/postprocess/schema.py`, I03 cua plan tich hop):
`personal_info{full_name, email, phone, github_url}`, `objective`, `experience[{company, job_title, start_date,
end_date, description[]}]`, `personal_projects[{name, role, team_size, start_date, end_date, github_url,
description[], tech_stack[]}]`, `education[{school, major, start_year, end_year, gpa}]`, `skills[]`,
`certificates[]`, `honours[]`, `languages[{language, note}]`; voi `?include=kg` them `skills_normalized`,
`implied_skills`, `skills_detected`, `related_skills`, `flags` (KG_FIELDS).

- `personal_info.*` duoc keo len cap goc (gia tri cap goc co san thang): can `email` / `phone` cho A2.
- Truong KG bi bo: la suy dien cua KG Module 1, khong phai noi dung CV (ky nang suy ra khong duoc tinh nhu co that).
  Luu y `content_hash` (A2) tinh tren JSON DAU VAO: ben gui nen bo truong KG truoc khi gui de KG doi khong sinh
  version CV moi.
- `experience[].end_date = null` (co `start_date`) -> `is_current = true` (quy uoc cua Module 1).
- Backend (I05) gui email TAI KHOAN trong `personal_info.email` va them `location` neu co.
- Phan hoi API cua recruitment-service boc CV trong vo `{"message", "code", "data": {...}}` (mau:
  `data/demo/cv/cv_parse_demo.json`). Backend gui sang cvmatch CV BEN TRONG (`CvMatchPayloads.cvPayload`), khong
  co vo; `unwrap_envelope` chi de chiu duoc khi ai do gui nguyen phan hoi (vd dan tay vao /docs, Postman).
"""

from __future__ import annotations

from typing import Any

from cvmatch.shared.text_tools.normalize import parse_ym

# truong cap goc: ten ngoai -> ten noi bo
TOP_LEVEL = {
    "name": "full_name",
    "fullname": "full_name",
    "ho_ten": "full_name",
    "mail": "email",
    "phone_number": "phone",
    "sdt": "phone",
    "dob": "birth_date",
    "date_of_birth": "birth_date",
    "address": "address",
    "objective": "summary",
    "about": "summary",
    "profile": "summary",
    "experience": "experiences",
    "work_experience": "experiences",
    "work_experiences": "experiences",
    "employment": "experiences",
    "project": "projects",
    "personal_projects": "projects",
    "honors": "honours",
    "awards": "honours",
    "educations": "education",
    "certifications": "certificates",
    "certificate": "certificates",
    "skill": "skills",
    "technical_skills": "skills",
}

EXPERIENCE = {
    "position": "title",
    "job_title": "title",
    "role": "title",
    "company_name": "company",
    "start_date": "start",
    "from": "start",
    "end_date": "end",
    "to": "end",
    "current": "is_current",
    "responsibilities": "description",
    "achievements": "description",
    "tech_stack": "technologies",
    "tools": "technologies",
    "type": "kind",
}

PROJECT = {
    "project_name": "name",
    "title": "name",
    "start_date": "start",
    "end_date": "end",
    "tech_stack": "technologies",
    "tools": "technologies",
    "team": "team_size",
    "type": "kind",
}

EDUCATION = {
    "university": "school",
    "school_name": "school",
    "field_of_study": "major",
    "field": "major",
    "degree": "level",
    "start_date": "start",
    "end_date": "end",
    "graduation": "end",
    "start_year": "start",
    "end_year": "end",
}


def _rename(obj: Any, mapping: dict[str, str]) -> Any:
    if not isinstance(obj, dict):
        return obj
    out: dict[str, Any] = {}
    for k, v in obj.items():
        key = mapping.get(k, k)
        if key in out and out[key] not in (None, "", []):  # khong de truong rong de len
            continue
        out[key] = v
    return out


# Truong do KG cua Module 1 them (`?include=kg`): khong dua vao matching
KG_FIELDS = ("skills_normalized", "implied_skills", "skills_detected", "related_skills", "flags")
PERSONAL_INFO = {"name": "full_name", "phone_number": "phone", "mail": "email", "github": "github_url"}


def _lift_personal_info(raw: dict) -> dict:
    info = raw.get("personal_info")
    if not isinstance(info, dict):
        return raw
    out = {k: v for k, v in raw.items() if k != "personal_info"}
    for k, v in _rename(info, PERSONAL_INFO).items():
        if out.get(k) in (None, "", []):
            out[k] = v
    return out


# vo ApiResponse cua backend: {"message": "Success", "code": 200, "data": {...CV...}}
ENVELOPE_KEYS = {"message", "code", "data", "status", "success", "errors", "error", "timestamp"}


def unwrap_envelope(raw: Any) -> Any:
    """Bo vo `{message, code, data}` neu co -> CV ben trong. Chi boc khi `data` la object va moi khoa cap goc
    deu la khoa cua vo (CV thuong khong co cac khoa nay). `data` khong phai object (vd parse loi, `data: null`)
    -> tra ve `data` de A1 bao `InvalidCV`."""
    if isinstance(raw, dict) and "data" in raw and set(raw) <= ENVELOPE_KEYS:
        return raw["data"]
    return raw


def adapt_cv(raw: dict, *, null_end_current: str = "all") -> dict:
    """JSON ngoai -> JSON theo ten truong noi bo. Khong doi gia tri.

    `null_end_current` (prep.experience, V-06): "all" -> moi muc `end_date = null` co start la dang lam; "latest" ->
    chi muc co start moi nhat trong `experience` (model de null vi khong doc duoc ngay thi muc cu khong bi cong
    thang toi hien tai)."""
    raw = unwrap_envelope(raw)
    if not isinstance(raw, dict):
        return raw
    if is_dataset_cv(raw):          # bo du lieu reranking (plan M02): da o ten truong noi bo
        return adapt_dataset_cv(raw)
    raw = {k: v for k, v in _lift_personal_info(raw).items() if k not in KG_FIELDS}
    cv = _rename(raw, TOP_LEVEL)
    for key, mapping in (("experiences", EXPERIENCE), ("projects", PROJECT), ("education", EDUCATION)):
        if isinstance(cv.get(key), list):
            cv[key] = [_rename(x, mapping) for x in cv[key]]
    if isinstance(raw.get("experience"), list) and isinstance(cv.get("experiences"), list):
        pairs = [(src, item) for src, item in zip(raw["experience"], cv["experiences"]) if _module1_current(src, item)]
        if null_end_current == "latest" and pairs:
            latest = _latest_start(raw["experience"])
            pairs = [(s, i) for s, i in pairs if latest is not None and parse_ym(s.get("start_date")) == latest]
        for _, item in pairs:
            item["is_current"] = True
    return cv


def _latest_start(items: list) -> str | None:
    starts = [parse_ym(x.get("start_date")) for x in items if isinstance(x, dict) and x.get("start_date")]
    starts = [s for s in starts if s]
    return max(starts) if starts else None


def _module1_current(src: Any, item: Any) -> bool:
    """Module 1: `end_date = null` nghia la DANG LAM (prompt: "end_date = null neu dang lam"). Chi ap dung khi
    muc co `start_date` va khai bao `end_date` ro rang, khong co `is_current`."""
    return (isinstance(src, dict) and isinstance(item, dict) and "end_date" in src and src["end_date"] in (None, "")
            and bool(src.get("start_date")) and "is_current" not in src and "current" not in src)


# --------------------------------------------------------------------------- reranking-dataset (plan M02 muc 9)
# Dinh dang `sections` cua bo du lieu tong hop (synthetic-bulk-03, synthetic-dev-01) -> CV noi bo, giu `source_id`
# de ghep nhan. bulk-03: title, summary, eNN = "chuc danh | yyyy-mm – yyyy-mm|present | boi canh", eNNbMM = gach,
# skills (chuoi, ngan cach dau phay). dev-01: summary, experience (mot doan: "Chuc danh tai Cong ty (MM/YYYY –
# MM/YYYY): cau. cau. Chuc danh tai ..."), skills.

import re as _re

_PROJECT_TITLE_RE = _re.compile(r"đồ án|dự án|project|capstone|thesis|luận văn|nghiên cứu viên|research", _re.I)
_DS_DATE = r"(?:\d{1,2}/\d{4}|[A-Za-z]{3,9}\.? \d{4}|\d{4})"
_DEV01_EXP_RE = _re.compile(r"(?:^|(?<=[.!?])\s+)([^.!?:()]{3,120}?)(?: tại |, )([^():]{2,120}?) \((" + _DS_DATE
                            + r")\s*[–-]\s*(" + _DS_DATE + r"|nay|hiện tại|[Pp]resent)\):\s*")
_MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                            "nov", "dec"))}


def _ds_date(s: str | None) -> str | None:
    s = (s or "").strip()
    if not s or s.lower() in ("present", "nay", "hiện tại", "now"):
        return None
    if _re.fullmatch(r"\d{1,2}/\d{4}", s):
        m, y = s.split("/")
        return f"{y}-{int(m):02d}"
    if (m := _re.fullmatch(r"([A-Za-z]{3,9})\.? (\d{4})", s)) and m.group(1)[:3].lower() in _MONTHS:
        return f"{m.group(2)}-{_MONTHS[m.group(1)[:3].lower()]:02d}"
    return s          # "2024" (A1 doc nam -> dates_quality partial) hoac "yyyy-mm"


def is_dataset_cv(raw: Any) -> bool:
    return isinstance(raw, dict) and isinstance(raw.get("sections"), dict) and "id" in raw


def adapt_dataset_cv(raw: dict) -> dict:
    sec = raw["sections"]
    out: dict[str, Any] = {"source_id": raw["id"], "summary": sec.get("summary") or None}
    if raw.get("language"):
        out["source_language"] = raw["language"]
    skills = sec.get("skills")
    out["skills"] = [s.strip() for s in _re.split(r"[,;]\s*", skills.rstrip(". ")) if s.strip()] if skills else []
    exps, projs = [], []
    for k in sorted(x for x in sec if _re.fullmatch(r"e\d+", x)):
        parts = [p.strip() for p in str(sec[k]).split(" | ")]
        title, when, context = (parts + ["", "", ""])[:3]
        start, _, end = (x.strip() for x in when.partition("–"))
        bullets = [sec[b] for b in sorted(x for x in sec if _re.fullmatch(rf"{k}b\d+", x))]
        current = end.lower() in ("present", "nay", "hiện tại", "now")
        item = {"start": _ds_date(start), "end": None if current else _ds_date(end), "description": bullets}
        if current:
            item["is_current"] = True
        if _PROJECT_TITLE_RE.search(title) and not _re.search(r"thực tập|intern", title, _re.I):
            projs.append({**item, "name": context or title, "role": title})
        else:
            exps.append({**item, "title": title, "company": context or None})
    blob = sec.get("experience")
    if isinstance(blob, str) and blob.strip():
        heads = list(_DEV01_EXP_RE.finditer(blob))
        for i, m in enumerate(heads):
            body = blob[m.end(): heads[i + 1].start() if i + 1 < len(heads) else len(blob)].strip()
            end = _ds_date(m.group(4))
            item = {"title": m.group(1).strip(), "company": m.group(2).strip(), "start": _ds_date(m.group(3)),
                    "end": end, "description": body}
            if end is None:
                item["is_current"] = True
            exps.append(item)
        if not heads:
            exps.append({"title": sec.get("title"), "description": blob})
    if sec.get("title") and not exps:
        out["headline"] = sec["title"]
    out["experiences"], out["projects"] = exps, projs
    return out
