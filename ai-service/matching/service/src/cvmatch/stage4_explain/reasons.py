"""Bước 4: đổi các feature đẩy điểm lên / kéo điểm xuống thành câu HR đọc hiểu, có số liệu của chính hồ sơ này.

Mô hình cho biết feature nào tác động mạnh nhất (`contrib_top`); mỗi feature thành MỘT câu, vd
    relevant_experience      -> "Đã làm công việc đúng nghề khoảng 52 tháng (tin cần 12 tháng)"
    required_skill_coverage  -> "Chưa thấy trong CV các kỹ năng bắt buộc" + ["Redux", "Vuex"]
Feature cùng nói một chuyện (vd tháng đúng nghề tính theo hai cách) chỉ ra một câu. Câu nào trái với số liệu (feature
kéo điểm xuống nhưng hồ sơ đạt mức tối đa) thì bỏ: mô hình so với hồ sơ khác, viết ra sẽ gây hiểu nhầm.

Mỗi lý do là {"text": câu, "items": [chữ trích từ JD]}; `items` được mẫu đặt trong ngoặc kép.
"""

from __future__ import annotations

MAX_ITEMS = 4            # số kỹ năng / trách nhiệm nêu tên trong một câu
_MONTHS_CAP = 60         # relevant_experience = số tháng / 60, kẹp ở 1
_NEVER = 120             # months_since_relevant khi chưa từng làm đúng nghề
_DURATIONS = {"experience_relevant", "experience_total"}


def _count(value: float) -> str:
    return f"{value:g}"


def _named(rows, *statuses, limit=MAX_ITEMS):
    return [r["text"] for r in rows if r["status"] in statuses][:limit]


def _relevant_row(rows):
    """Tiêu chí "số năm đúng nghề" của tin (nếu có): số tháng ở đó là số HR nhìn thấy, câu lý do phải khớp với nó."""
    return next((r for r in rows if r["type"] == "experience_relevant" and r["value"].get("months") is not None), None)


def _experience(sign, value, rows):
    row = _relevant_row(rows)
    if row is not None:
        months, needed = row["value"]["months"], row["value"].get("threshold")
        if sign == "neg" and row["status"] == "met" or sign == "pos" and not months:
            return None                # đủ số tháng tin cần thì không phải điểm trừ
        if row["status"] == "unknown":
            return ("Chưa tính đủ thời gian làm đúng nghề vì CV có mục chưa rõ ngày hoặc chưa rõ nghề", []) \
                if sign == "neg" else None
        if not months:
            return "Chưa thấy công việc đúng nghề trong CV", []
        near = " hoặc nghề gần (quy đổi)" if row["value"].get("has_adjacent") else ""
        return (f"{'Đã' if sign == 'pos' else 'Mới'} làm công việc đúng nghề{near} khoảng {_count(round(months))} tháng"
                f" (tin cần {_count(needed)} tháng)", [])
    if value is None:
        return ("Chưa tính được thời gian làm đúng nghề vì CV có mục không ghi ngày", []) if sign == "neg" else None
    if sign == "neg" and value >= 1 or sign == "pos" and value <= 0:
        return None
    if value <= 0:
        return "Chưa thấy công việc đúng nghề trong CV", []
    months = round(value * _MONTHS_CAP)
    amount = f"từ {_MONTHS_CAP} tháng trở lên" if value >= 1 else f"khoảng {months} tháng"
    needed = next((r["value"]["threshold"] for r in rows
                   if r["type"] in _DURATIONS and r["value"].get("threshold")), None)
    note = f" (tin cần {_count(needed)} tháng)" if needed else ""
    # feature này nhân số tháng với mức liên quan của từng công việc, không phải số tháng đếm trên lịch
    return f"{'Kinh nghiệm' if sign == 'pos' else 'Kinh nghiệm mới'} sát với vị trí, quy đổi {amount}{note}", []


def _recency(sign, value, rows):
    row = _relevant_row(rows)
    if row is not None and not row["value"]["months"]:
        return None                    # không có tháng đúng nghề nào thì không nói "lần gần nhất"
    if value is None or (sign == "neg" and value <= 0) or (sign == "pos" and value >= _NEVER):
        return None
    if value >= _NEVER:
        return "Chưa thấy công việc đúng nghề trong CV", []
    if value <= 0:
        return "Đang làm hoặc vừa làm công việc đúng nghề", []
    return f"Lần gần nhất làm đúng nghề cách đây {_count(round(value))} tháng", []


def _skills(required):
    kind = "bắt buộc" if required else "ưu tiên"

    def build(sign, value, rows):
        skills = [r for r in rows if r["type"] == "skill_group" and r["required"] == required]
        if sign == "pos":
            met = [r for r in skills if r["status"] == "met"]
            return (f"Có bằng chứng cho {len(met)}/{len(skills)} kỹ năng {kind}", _named(met, "met")) if met else None
        missing = _named(skills, "unknown", "not_met")
        if missing:
            total = sum(r["status"] in ("unknown", "not_met") for r in skills)
            more = f" ({total} kỹ năng, nêu {len(missing)})" if total > len(missing) else ""
            return f"Chưa thấy trong CV các kỹ năng {kind}{more}", missing
        partial = _named(skills, "partial")
        return (f"Kỹ năng {kind} mới chỉ được liệt kê, chưa thấy dùng trong công việc", partial) if partial else None
    return build


def _depth(sign, value, rows):
    if sign == "pos":
        return "Dùng các kỹ năng bắt buộc nhiều trong công việc gần đây", []
    return "Thời gian dùng các kỹ năng bắt buộc trong công việc còn ngắn hoặc CV không ghi rõ", []


def _responsibilities(sign, value, rows):
    tasks = [r for r in rows if r["type"] == "responsibility"]
    if not tasks:
        return None
    if sign == "pos":
        met = _named(tasks, "met", limit=len(tasks))
        return (f"CV có nội dung gần với {len(met)}/{len(tasks)} trách nhiệm và yêu cầu của tin", met[:2]) if met else None
    missing = _named(tasks, "unknown", "not_met", limit=len(tasks))
    if missing:
        return f"{len(missing)}/{len(tasks)} trách nhiệm và yêu cầu của tin chưa có câu thật gần trong CV", missing[:2]
    partial = _named(tasks, "partial", limit=len(tasks))
    return (f"{len(partial)}/{len(tasks)} trách nhiệm và yêu cầu của tin mới có câu gần một phần trong CV", partial[:2]) if partial else None


def _fixed(pos, neg, *, best=None):
    """Câu cố định. `best`: feature đã đạt mức này thì không viết câu trừ điểm."""
    def build(sign, value, rows):
        if sign == "neg" and best is not None and value is not None and value >= best:
            return None
        return (pos if sign == "pos" else neg), []
    return build


def _in_role(sign, value, rows):
    row = _relevant_row(rows)
    if row is not None and row["status"] == ("met" if sign == "neg" else "not_met"):
        return None                    # trái với dòng số năm đúng nghề ngay bên dưới
    return ("Phần việc khớp với tin nằm trong công việc đúng nghề" if sign == "pos"
            else "Phần việc khớp với tin ít nằm trong công việc đúng nghề"), []


def _title(sign, value, rows):
    if sign == "pos":
        return "Chức danh gần đây sát với vị trí tuyển", []
    same = any(r["type"] == "title_level" and r["status"] == "met" for r in rows)     # "Tester" với tin "Manual Tester"
    return None if same or value is not None and value >= 0.95 else ("Chức danh gần đây khác với vị trí tuyển", [])


def _level(gap):
    def build(sign, value, rows):
        if value is None:
            return None                # tin không cho biết cấp bậc, hoặc không suy được cấp bậc của CV
        if sign == "pos":
            return "Cấp bậc suy từ CV phù hợp với vị trí", []
        if value >= 1 or gap == 0:
            return None
        if gap is None:
            return "Cấp bậc suy từ CV chưa sát với cấp bậc của tin", []
        return f"Cấp bậc suy từ CV {'cao' if gap > 0 else 'thấp'} hơn cấp bậc của tin", []
    return build


# feature -> (nhóm nội dung để chống lặp, hàm viết câu)
_BUILDERS = {
    "title_match": ("title", _title),
    "relevant_experience": ("experience", _experience),
    "relevant_experience_kb": ("experience", _experience),
    "months_since_relevant": ("recency", _recency),
    "months_since_relevant_kb": ("recency", _recency),
    "required_skill_coverage": ("required", _skills(True)),
    "core_tech_evidence": ("required", _skills(True)),
    "required_skill_depth": ("depth", _depth),
    "preferred_skill_coverage": ("preferred", _skills(False)),
    "responsibility_coverage": ("tasks", _responsibilities),
    "criteria_coverage": ("tasks", _responsibilities),
    "responsibility_in_role": ("in_role", _in_role),
    "domain_match": ("domain", _fixed("Đã làm trong lĩnh vực của tin", "Chưa thấy kinh nghiệm trong lĩnh vực của tin",
                                      best=1.0)),
    "document_similarity": ("document", _fixed("Nội dung hồ sơ nhìn chung gần với tin tuyển",
                                               "Nội dung hồ sơ nhìn chung khác với tin tuyển")),
}


def build_reasons(contrib_top, features, rows, level_gap=None) -> dict[str, list[dict]]:
    """{"pos": [...], "neg": [...]}: tối đa 3 lý do mỗi phía, theo thứ tự tác động của mô hình."""
    out: dict[str, list[dict]] = {"pos": [], "neg": []}
    if contrib_top is None or features is None:
        return out
    builders = {**_BUILDERS, "level_fit": ("level", _level(level_gap))}
    for sign, reasons in out.items():
        topics, texts = set(), set()
        for feature in getattr(contrib_top, sign):
            topic, build = builders.get(feature, (None, None))
            if build is None or topic in topics:
                continue
            value = features.get(feature)
            # "Đã làm 24 tháng" đi cùng "chưa từng làm đúng nghề": có việc liên quan nhưng không việc nào đủ sát nghề
            if topic == "recency" and value is not None and value >= _NEVER and (
                    (features.get("relevant_experience") or 0) > 0 or _relevant_row(rows) is not None):
                continue
            built = build(sign, value, rows)
            if built is None or built[0] in texts:
                continue
            topics.add(topic)
            texts.add(built[0])
            reasons.append({"text": built[0], "items": built[1]})
        del reasons[3:]
    return out
