"""Bước 6 của luồng CV: đọc thông tin tổng quát. Thiếu dữ liệu thì để None, không đoán.

- Số năm kinh nghiệm: hợp các khoảng thời gian của việc làm chính thức (phần chồng nhau tính một lần, cách đếm tháng
  ở `shared/months.py`); KHÔNG lấy con số ứng viên tự ghi trong phần giới thiệu. Thực tập tính riêng `intern_months`.
  Mục thiếu ngày -> không tính, gắn cờ `years_uncertain`.
- Nhóm nghề từng mục: chỉ tra bảng chức danh (`rule`, xem shared/knowledge_base/role_classifier.py). Chức danh lạ
  hoặc chung chung ("Developer") để None; bước 8 và 9 đoán tiếp bằng kỹ năng trong mục và chức danh mẫu gần nhất.
  Không đếm từ khoá trong câu mô tả: một câu "làm việc với tester" từng lật nghề của người viết Java thành QA.
- Cấp bậc: từ cấp bậc trong chức danh gần nhất (`title`); không có thì suy từ số năm (`inferred`).
- Học vấn (bậc, ngành, trường, GPA) và ngoại ngữ.
"""

from __future__ import annotations

import re

from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.shared.months import add_months, count_months, month_span, ym_to_index
from cvmatch.shared.text_tools.education_and_languages import cv_language_scores, degree_level, education_major_group, gpa_from_text, parse_gpa, \
    school_level
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord, EducationRow, ExperienceRow, LanguageRow

def months_between(start: str, end: str) -> int:
    return ym_to_index(end) - ym_to_index(start)


_STUDYING_RE = re.compile(r"đang học|dang hoc|studying|sinh viên năm|in progress|expected")


def _keyword_patterns(context: CvContext) -> dict[str, re.Pattern]:
    """Mỗi nhóm nghề một regex khớp mọi từ khoá của nhóm (tạo một lần, lưu trong context để dùng lại cho cả lô)."""
    cache = context.extra.get("_role_kw_re")
    if cache is None:
        cache = {
            group: re.compile(r"(?<![\w.#+])(?:" + "|".join(re.escape(k) for k in sorted(keywords, key=len,
                                                                                         reverse=True))
                              + r")(?![\w+#])")
            for group, keywords in context.role_keywords.items() if keywords
        }
        context.extra["_role_kw_re"] = cache
    return cache


def role_by_keywords(text: str, context: CvContext) -> tuple[str | None, float | None]:
    """Đoán nhóm nghề bằng cách đếm từ khoá. Chỉ còn dùng cho JD (nhóm phụ của JD "lai"), không dùng cho CV. -> (nhóm, độ tin) hoặc (None, None) nếu không rõ ràng.

    Vd mô tả có 6 từ khoá Backend, 2 từ khoá Frontend, tỉ lệ yêu cầu 2,0 -> 6 >= 2 x 2 -> Backend, độ tin 6/8 = 0,75.
    """
    counts = sorted(((len(pattern.findall(text)), group) for group, pattern in _keyword_patterns(context).items()),
                    reverse=True)
    if not counts or counts[0][0] == 0:
        return None, None
    top, second = counts[0][0], (counts[1][0] if len(counts) > 1 else 0)
    if top >= context.settings.prep.experience.role_keyword_ratio * second:
        return counts[0][1], round(top / (top + second), 2)
    return None, None


def _exp_kind(section: str, item: dict, title_level: int | None) -> str:
    """Loại mục: job (việc làm), intern (thực tập), project_team (dự án nhóm), project_personal (dự án cá nhân)."""
    kind = normalize(str(item.get("kind") or ""))
    if section == "experience":
        if "intern" in kind or "thực tập" in kind or title_level == 0:
            return "intern"
        return "job"
    if "team" in kind or "nhóm" in kind:
        return "project_team"
    if "personal" in kind or "cá nhân" in kind:
        return "project_personal"
    team_size = item.get("team_size")
    return "project_team" if isinstance(team_size, int) and team_size > 1 else "project_personal"


def _dates_quality(record: CvRecord, key: str, src: int, item: dict) -> str:
    """ok: đủ ngày · partial: thiếu ngày kết thúc hoặc chỉ ghi năm · missing: không có ngày bắt đầu."""
    if not item.get("start"):
        return "missing"
    if not item.get("end") and not item.get("is_current"):
        return "partial"
    if f"{key}[{src}].start" in record.date_year_only or f"{key}[{src}].end" in record.date_year_only:
        return "partial"
    return "ok"


def _infer_level(years: float | None, table: list[tuple[float, int]]) -> int | None:
    """Cấp bậc theo số năm: lấy dòng cuối cùng trong bảng có số năm tối thiểu <= `years`."""
    if years is None:
        return None
    level = None
    for min_years, rank in table:
        if years >= min_years:
            level = rank
    return level


def extract_cv_profile(record: CvRecord, context: CvContext) -> CvRecord:
    cv = record.anon_json or {}
    rows: list[ExperienceRow] = []

    for section, key in (("experience", "experiences"), ("project", "projects")):
        items = cv.get(key) or []
        for idx, src in enumerate(record.item_order.get(section, [])):
            item = items[src]
            title = item.get("title") if section == "experience" else (item.get("role") or item.get("name"))
            level = context.lookup.split_title(title)[0] if title else None
            # Bước 1 của xếp nhóm nghề: chỉ tra bảng chức danh. Chức danh lạ hoặc chung chung để None ở đây;
            # bước 8 (kỹ năng trong mục) và bước 9 (chức danh mẫu gần nhất, cần model) đoán tiếp.
            decision = context.roles.by_title(title)
            role, confidence, role_src = decision.group, decision.confidence, decision.source
            is_current = bool(item.get("is_current"))
            span = month_span(item.get("start"), item.get("end"), is_current=is_current)
            rows.append(ExperienceRow(
                idx=idx, src_index=src, section=section,
                kind=_exp_kind(section, item, level if section == "experience" else None),
                title_raw=title, role_group=role, role_group_conf=confidence, role_group_src=role_src,
                title_generic=decision.generic, title_role_groups=context.roles.groups_in_title(title),
                start_ym=item.get("start"), end_ym=item.get("end"), is_current=is_current,
                months=len(span) if span is not None else None,
                dates_quality=_dates_quality(record, key, src, item),
            ))
    record.experiences = rows

    # ---- số năm kinh nghiệm (chỉ việc làm chính thức), thực tập tính riêng
    jobs = [r for r in rows if r.kind == "job"]
    interns = [r for r in rows if r.kind == "intern"]
    spans = {id(r): month_span(r.start_ym, r.end_ym, is_current=r.is_current) for r in jobs + interns}
    if any(spans[id(r)] is None for r in jobs + interns):
        record.add_flag("years_uncertain")
    job_spans = [spans[id(r)] for r in jobs if spans[id(r)] is not None]
    if not jobs:
        years = 0.0
    elif job_spans:
        years = round(count_months(job_spans) / 12, 1)
    else:
        years = None
    record.meta.years_experience = years
    record.meta.intern_months = count_months(spans[id(r)] for r in interns)

    # ---- nhóm nghề + cấp bậc từ chức danh gần nhất
    recent = next((r for r in rows if r.section == "experience"), None)
    if recent is not None:
        record.meta.role_group = recent.role_group
        level, _ = context.lookup.split_title(recent.title_raw)
        if level is not None:
            record.meta.level_rank, record.meta.level_source = level, "title"
    if record.meta.level_rank is None:
        inferred = _infer_level(years if jobs else None, context.settings.prep.level_from_years)
        if inferred is not None:
            record.meta.level_rank, record.meta.level_source = inferred, "inferred"

    # ---- học vấn. Tên trường / GPA đã bị bước ẩn danh bỏ khỏi anon_json -> đọc từ raw_json (cùng thứ tự mục), chỉ
    #      lưu THẺ trường (mã trong schools.yaml) và GPA đã quy đổi, không lưu tên trường.
    edu_items = cv.get("education") or []
    raw_edu = (record.raw_json or {}).get("education") or []
    order = sorted(range(len(edu_items)), key=lambda i: edu_items[i].get("end") or "", reverse=True)  # mới -> cũ
    edu_rows: list[EducationRow] = []
    for idx, src in enumerate(order):
        item = edu_items[src]
        end = item.get("end")
        status_text = " ".join(str(item.get(k) or "") for k in ("status", "end_raw"))
        expected = end
        if _STUDYING_RE.search(status_text) or (end and end > record.ingest_ym):
            status = "studying"
        elif end:
            status = "graduated"
        elif (education_settings := context.settings.prep.education) and (start := item.get("start")) and \
                months_between(start, record.ingest_ym) <= 12 * education_settings.max_study_years:
            # CV không có trường "đang học"; năm bắt đầu còn gần mà chưa có năm kết thúc -> đang học
            status, expected = "studying", add_months(start, 12 * education_settings.default_duration_years)
            record.add_flag("edu_end_inferred")
        else:
            status = "unknown"
        major = item.get("major")
        raw = raw_edu[src] if src < len(raw_edu) and isinstance(raw_edu[src], dict) else {}
        school_tags, gpa = None, None
        if context.schools is not None:
            school = raw.get("school")
            school_tags = context.schools.tags(school) if school and str(school).strip() else None
            # không có ô GPA -> tìm xếp loại trong các ô chữ khác của mục học vấn ("Tốt nghiệp loại Giỏi")
            gpa = parse_gpa(raw.get("gpa")) or gpa_from_text(" ".join(
                str(v) for k, v in raw.items() if k not in ("school", "major", "gpa") and isinstance(v, str)))
        edu_rows.append(EducationRow(
            # CV không ghi bậc học -> bậc ghi lẫn trong ô ngành ("B.E.", "Bachelor of Science"), rồi tên trường
            # ("Học viện ...", "... University")
            idx=idx, level=(degree_level(item.get("level")) or item.get("level") or degree_level(major)
                            or school_level(raw.get("school"))),
            major_raw=major,
            major_group=education_major_group(major, context.lookup) if major else None,
            status=status, end_year=int(end[:4]) if end else None,
            expected_end_ym=expected if status == "studying" else None,
            school_tags=school_tags, gpa=gpa[0] if gpa else None, gpa_scale=gpa[1] if gpa else None,
        ))
    record.education = edu_rows
    if context.language_tests is not None:
        record.languages = [LanguageRow(idx=i, lang=s.lang, test=s.test, score=s.score, cefr=s.cefr, text=s.text)
                         for i, s in enumerate(cv_language_scores(record.raw_json or {}, context.language_tests))]
    record.meta.major_group = next((r.major_group for r in edu_rows if r.major_group), None)
    return record
