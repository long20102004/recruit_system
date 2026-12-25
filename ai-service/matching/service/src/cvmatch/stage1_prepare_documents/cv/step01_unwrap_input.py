"""Bước 1 (phần đầu): đổi tên trường của CV JSON từ nhiều nguồn về một bộ tên chuẩn dùng trong module.

Mỗi nguồn đặt tên khác nhau ("job_title", "position", "role" đều là chức danh). Các bảng bên dưới ánh xạ tên ngoài ->
tên trong; tên không có trong bảng giữ nguyên. Chỉ đổi tên, không đổi giá trị.

Định dạng của module bóc tách CV (ai-service/extraction):
`personal_info{full_name, email, phone, github_url}`, `objective`, `experience[{company, job_title, start_date,
end_date, description[]}]`, `personal_projects[{name, role, team_size, start_date, end_date, github_url,
description[], tech_stack[]}]`, `education[{school, major, start_year, end_year, gpa}]`, `skills[]`,
`certificates[]`, `honours[]`, `languages[{language, note}]`; khi gọi kèm `?include=kg` có thêm các trường suy diễn
`skills_normalized`, `implied_skills`, `skills_detected`, `related_skills`, `flags` (KG_FIELDS).

- `personal_info.*` được kéo lên cấp gốc: cần `email` / `phone` để chống trùng.
- Các trường suy diễn (KG_FIELDS) bị bỏ: đó là kỹ năng được đoán ra, không phải ứng viên viết, không được tính như có
  thật. Lưu ý mã băm chống trùng tính trên JSON ĐẦU VÀO: bên gửi nên bỏ các trường này trước để chúng thay đổi không
  sinh phiên bản CV mới.
- `experience[].end_date = null` (có `start_date`) -> đang làm (quy ước của module bóc tách).
- Backend gửi email TÀI KHOẢN trong `personal_info.email` và thêm `location` nếu có.
- API của recruitment-service bọc CV trong vỏ `{"message", "code", "data": {...}}`. Backend gửi sang cvmatch phần CV
  BÊN TRONG (không vỏ); `unwrap_envelope` chỉ để chịu được khi ai đó dán nguyên phản hồi (vd thử bằng /docs, Postman).
"""

from __future__ import annotations

from typing import Any

from cvmatch.shared.text_tools.normalize import parse_ym

# trường cấp gốc: tên ngoài -> tên trong module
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
    """Đổi tên khoá của một dict theo bảng. Hai khoá ngoài cùng đổi về một tên -> giữ giá trị không rỗng."""
    if not isinstance(obj, dict):
        return obj
    renamed: dict[str, Any] = {}
    for key, value in obj.items():
        new_key = mapping.get(key, key)
        if new_key in renamed and renamed[new_key] not in (None, "", []):  # không để giá trị rỗng đè lên
            continue
        renamed[new_key] = value
    return renamed


# Trường suy diễn do module bóc tách thêm (`?include=kg`): không đưa vào matching
KG_FIELDS = ("skills_normalized", "implied_skills", "skills_detected", "related_skills", "flags")
PERSONAL_INFO = {"name": "full_name", "phone_number": "phone", "mail": "email", "github": "github_url"}


def _lift_personal_info(raw: dict) -> dict:
    info = raw.get("personal_info")
    if not isinstance(info, dict):
        return raw
    lifted = {k: v for k, v in raw.items() if k != "personal_info"}
    for key, value in _rename(info, PERSONAL_INFO).items():
        if lifted.get(key) in (None, "", []):
            lifted[key] = value
    return lifted


# vỏ phản hồi API của backend: {"message": "Success", "code": 200, "data": {...CV...}}
ENVELOPE_KEYS = {"message", "code", "data", "status", "success", "errors", "error", "timestamp"}


def unwrap_envelope(raw: Any) -> Any:
    """Bỏ vỏ `{message, code, data}` nếu có -> CV bên trong.

    Chỉ bóc khi mọi khoá cấp gốc đều là khoá của vỏ (CV thường không có các khoá này). `data` không phải object
    (vd `data: null` khi bóc tách lỗi) -> trả về `data` để bước kiểm tra báo `InvalidCV`.
    """
    if isinstance(raw, dict) and "data" in raw and set(raw) <= ENVELOPE_KEYS:
        return raw["data"]
    return raw


def adapt_cv(raw: dict, *, null_end_current: str = "all") -> dict:
    """JSON ngoài -> JSON theo tên trường của module. Không đổi giá trị.

    `null_end_current`: "all" -> mọi mục `end_date = null` có ngày bắt đầu là đang làm; "latest" -> từ hai mục như vậy
    thì chỉ nhận mục bắt đầu gần nhất (module bóc tách cũng để null khi không đọc được ngày, nên mục cũ không bị kéo dài tới hiện tại).
    """
    raw = unwrap_envelope(raw)
    if not isinstance(raw, dict):
        return raw
    if is_dataset_cv(raw):          # CV của bộ dữ liệu tổng hợp (dùng để train / đánh giá)
        return adapt_dataset_cv(raw)
    raw = {k: v for k, v in _lift_personal_info(raw).items() if k not in KG_FIELDS}
    cv = _rename(raw, TOP_LEVEL)
    for key, mapping in (("experiences", EXPERIENCE), ("projects", PROJECT), ("education", EDUCATION)):
        if isinstance(cv.get(key), list):
            cv[key] = [_rename(x, mapping) for x in cv[key]]
    if isinstance(raw.get("experience"), list) and isinstance(cv.get("experiences"), list):
        pairs = [(src, item) for src, item in zip(raw["experience"], cv["experiences"]) if _module1_current(src, item)]
        # Chỉ một mục bỏ trống ngày kết thúc thì đó là việc đang làm, dù có việc ngắn khác bắt đầu sau nó
        if null_end_current == "latest" and len(pairs) > 1:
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
    """Module bóc tách: `end_date = null` nghĩa là ĐANG LÀM. Chỉ áp dụng khi mục có `start_date`, có khai báo
    `end_date` rõ ràng, và không có `is_current`."""
    return (isinstance(src, dict) and isinstance(item, dict) and "end_date" in src and src["end_date"] in (None, "")
            and bool(src.get("start_date")) and "is_current" not in src and "current" not in src)


# --------------------------------------------------------------------------- CV của bộ dữ liệu tổng hợp
# Định dạng `sections` của bộ dữ liệu tổng hợp -> CV theo tên trường của module, giữ `source_id` để ghép nhãn.
# Kiểu 1: title, summary, eNN = "chức danh | yyyy-mm – yyyy-mm|present | bối cảnh", eNNbMM = gạch đầu dòng,
#         skills (chuỗi, ngăn bằng dấu phẩy).
# Kiểu 2: summary, experience (một đoạn: "Chức danh tại Công ty (MM/YYYY – MM/YYYY): câu. câu. Chức danh tại ..."),
#         skills.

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
    return s          # "2024" (bước 1 đọc thành năm) hoặc "yyyy-mm"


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
