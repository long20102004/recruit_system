"""Bước 2.2, nhánh Role: xếp CV theo kinh nghiệm đúng nhóm nghề JD cần, và số tháng có vừa khoảng JD muốn không.

    điểm = độ đúng nghề x độ vừa số tháng

- Độ đúng nghề = relevant_months / raw_months: trung bình trọng số (cùng nhóm 1,0, nhóm kề 0,6) trên các tháng liên quan.
- Độ vừa số tháng: 1 nếu số tháng nằm trong khoảng [thấp, cao] của JD; ít hơn "thấp" thì giảm tuyến tính
  (tháng / thấp); nhiều hơn "cao" thì giảm dần, thấp nhất còn `over_floor` (người quá nhiều kinh nghiệm vẫn được xét).
- Khoảng [thấp, cao]: lấy từ số năm JD ghi (thiếu "cao" -> thấp + 36 tháng); không có thì theo cấp bậc; không có nữa
  thì [24 tháng, vô cùng).

Ví dụ: JD cần 2-4 năm (24-48 tháng), CV có 18 tháng Backend thuần -> 1,0 x 18/24 = 0,75.

Bằng điểm thì xếp theo: tỉ lệ tháng đúng nghề trên tổng tháng đi làm, rồi tháng gần nhất làm đúng nghề, rồi mã.
Các CV bằng điểm được RRF chia đều thứ hạng (khoá `tie`, xem step3_merge_branches.py).
Toàn bộ tính trong SQL trên bảng `cv_role_fit` đã tính sẵn ở bước 1.
"""

import json


def target_range(min_years, max_years, level_rank, settings) -> tuple[float, float | None]:
    """Khoảng số tháng JD muốn [thấp, cao]; cao = None là không giới hạn trên."""
    if min_years is not None or max_years is not None:
        lo = float(min_years) * 12 if min_years is not None else 0.0
        hi = float(max_years) * 12 if max_years is not None else lo + settings.span_if_no_max
        return lo, max(hi, lo)
    if level_rank is not None and level_rank in settings.level_months:
        lo, hi = settings.level_months[level_rank]
        return float(lo), None if hi is None else float(hi)
    return float(settings.saturate_months), None


def fit(months: float, lo: float, hi: float | None, settings) -> float:
    """Độ vừa số tháng (bản Python của công thức trong `_score_sql`, dùng cho test và giải thích)."""
    if lo > 0 and months < lo:
        return months / lo
    if hi is not None and months > hi:
        return max(settings.over_floor, 1 - (1 - settings.over_floor) * (months - hi) / settings.over_decay_months)
    return 1.0


def _score_sql(lo: str, hi: str) -> str:
    """Biểu thức SQL của "độ đúng nghề x độ vừa số tháng", làm tròn 6 chữ số để hai CV bằng điểm là bằng thật
    (không lệch nhau ở chữ số thứ 15 do sai số máy tính)."""
    return f"""round((r.relevant_months / coalesce(r.raw_months, r.relevant_months) * CASE
            WHEN {lo} > 0 AND coalesce(r.raw_months, r.relevant_months) < {lo}
                THEN coalesce(r.raw_months, r.relevant_months) / {lo}
            WHEN {hi} IS NOT NULL AND coalesce(r.raw_months, r.relevant_months) > {hi}
                THEN greatest(%(floor)s, 1 - (1 - %(floor)s) * (coalesce(r.raw_months, r.relevant_months) - {hi})
                                             / %(decay)s)
            ELSE 1 END)::numeric, 6)"""


# Tỉ lệ tháng đúng nghề / tổng tháng đi làm (tiêu chí phá hoà)
_RATIO = """round((r.relevant_months / greatest(coalesce(r.work_months, r.relevant_months), r.relevant_months))::numeric, 4)"""


def _named(cte: str, params) -> tuple[str, dict]:
    """Đổi tham số theo vị trí (%s) của đoạn SQL điều kiện loại cứng thành tham số theo tên (%(p0)s, %(p1)s...),
    để ghép được với phần SQL phía sau vốn dùng tham số theo tên."""
    names = {f"p{i}": v for i, v in enumerate(params)}
    parts = cte.replace("%%", "\x00").split("%s")       # tạm thay "%%" (dấu % thật) để không bị cắt nhầm
    if len(parts) - 1 != len(params):
        raise ValueError("so tham so CTE khong khop")
    text = "".join(p + (f"%(p{i})s" if i < len(params) else "") for i, p in enumerate(parts))
    return text.replace("\x00", "%%"), names


def _ranked(cur, scope, sql_body: str, extra: dict):
    cte, params = scope
    text, named = _named(cte, params)
    return cur.execute(text + sql_body, {**named, **extra}).fetchall()


def jd_to_cvs(cur, scope, limit, jd_key, min_conf, rng=None):
    """Chiều JD -> CV. Trả về ([{item_id, score, tie}], lý do bỏ qua hoặc None)."""
    query = cur.execute("""
        SELECT q.target_groups, m.min_years, m.max_years, m.level_rank
        FROM jd_query q LEFT JOIN jd_meta m USING (jd_id, version)
        WHERE (q.jd_id, q.version) = (%s, %s)""", jd_key).fetchone()
    groups = query["target_groups"] if query else []
    targets = [g["group"] for g in groups if g["conf"] >= min_conf]    # chỉ dùng nhóm nghề đủ chắc chắn
    if not targets:
        return [], "low_group_confidence" if groups else "no_target_groups"
    settings = rng if rng is not None else _default_range()
    lo, hi = target_range(query["min_years"], query["max_years"], query["level_rank"], settings)
    rows = _ranked(cur, scope, f"""
        , scored AS (
            SELECT e.item_id, {_score_sql('%(lo)s::real', '%(hi)s::real')} AS score, {_RATIO} AS ratio,
                   r.last_relevant_ym AS last
            FROM eligible e JOIN cv_role_fit r ON r.cv_id = e.item_id
            WHERE r.target_group = ANY(%(targets)s::text[])
        )
        SELECT item_id, max(score) AS score, max(ratio) AS ratio, max(last) AS last FROM scored
        GROUP BY item_id
        ORDER BY score DESC, ratio DESC, last DESC NULLS LAST, item_id
        LIMIT %(limit)s
        """, {"lo": lo, "hi": hi, "floor": settings.over_floor, "decay": settings.over_decay_months,
              "targets": targets, "limit": limit})
    return [_tie(r) for r in rows], None


def cv_to_jds(cur, scope, limit, cv_id, min_conf, rng=None):
    """Chiều CV -> JD: cùng công thức, nhưng khoảng [thấp, cao] tính riêng cho từng JD ngay trong SQL."""
    settings = rng if rng is not None else _default_range()
    levels = json.dumps([{"rank": k, "lo": v[0], "hi": v[1]} for k, v in settings.level_months.items()])
    rows = _ranked(cur, scope, f"""
        , ranges AS (
            SELECT e.item_id, e.version,
                   CASE WHEN m.min_years IS NOT NULL OR m.max_years IS NOT NULL THEN coalesce(m.min_years, 0) * 12
                        WHEN lv.rank IS NOT NULL THEN lv.lo ELSE %(sat)s END::real AS lo,
                   CASE WHEN m.min_years IS NOT NULL OR m.max_years IS NOT NULL
                            THEN greatest(coalesce(m.max_years * 12, m.min_years * 12 + %(span)s), coalesce(m.min_years, 0) * 12)
                        WHEN lv.rank IS NOT NULL THEN lv.hi END::real AS hi
            FROM eligible e LEFT JOIN jd_meta m ON (m.jd_id, m.version) = (e.item_id, e.version)
            LEFT JOIN jsonb_to_recordset(%(levels)s::jsonb) AS lv(rank int, lo real, hi real) ON lv.rank = m.level_rank
        ), scored AS (
            SELECT g.item_id, {_score_sql('g.lo', 'g.hi')} AS score, {_RATIO} AS ratio, r.last_relevant_ym AS last
            FROM ranges g JOIN jd_query q ON (q.jd_id, q.version) = (g.item_id, g.version)
            CROSS JOIN LATERAL jsonb_to_recordset(q.target_groups) AS t("group" text, conf real)
            JOIN cv_role_fit r ON r.target_group = t."group" AND r.cv_id = %(cv)s
            WHERE t.conf >= %(min_conf)s
        )
        SELECT item_id, max(score) AS score, max(ratio) AS ratio, max(last) AS last FROM scored
        GROUP BY item_id
        ORDER BY score DESC, ratio DESC, last DESC NULLS LAST, item_id
        LIMIT %(limit)s
        """, {"sat": settings.saturate_months, "span": settings.span_if_no_max, "levels": levels,
              "floor": settings.over_floor, "decay": settings.over_decay_months, "cv": cv_id, "min_conf": min_conf,
              "limit": limit})
    return [_tie(r) for r in rows], None


def _tie(row) -> dict:
    return {"item_id": row["item_id"], "score": row["score"], "tie": (row["ratio"], row["last"])}


def _default_range():
    from cvmatch.shared.settings import RoleTargetRange

    return RoleTargetRange()
