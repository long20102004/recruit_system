"""Nhanh Role (retrieve-2.1, M12 D-2 - doi thiet ke 6.1).

Diem = rel(nhom) x fit(thang lien quan, khoang muc tieu [lo, hi] cua JD):
- rel = relevant_months / raw_months (trung binh trong so cung nhom 1 / ke 0,6 tren cac thang lien quan);
- fit = 1 trong [lo, hi]; duoi lo giam tuyen tinh m / lo; tren hi giam deu toi san `over_floor`.
Khoang muc tieu: min_years / max_years cua JD (thieu max -> lo + span), roi bang cap bac, roi bao hoa [24, inf).
Pha hoa: ti le thang lien quan / tong thang di lam trong cua so, roi thang gan nhat, cuoi cung ID.
Hang dong diem chia trung binh o RRF (fusion) qua khoa `tie`.
"""

import json


def target_range(min_years, max_years, level_rank, settings) -> tuple[float, float | None]:
    """[lo, hi] theo thang; hi None = khong gioi han tren."""
    if min_years is not None or max_years is not None:
        lo = float(min_years) * 12 if min_years is not None else 0.0
        hi = float(max_years) * 12 if max_years is not None else lo + settings.span_if_no_max
        return lo, max(hi, lo)
    if level_rank is not None and level_rank in settings.level_months:
        lo, hi = settings.level_months[level_rank]
        return float(lo), None if hi is None else float(hi)
    return float(settings.saturate_months), None


def fit(months: float, lo: float, hi: float | None, settings) -> float:
    if lo > 0 and months < lo:
        return months / lo
    if hi is not None and months > hi:
        return max(settings.over_floor, 1 - (1 - settings.over_floor) * (months - hi) / settings.over_decay_months)
    return 1.0


def _score_sql(lo: str, hi: str) -> str:
    """Bieu thuc SQL cua rel x fit, lam tron 6 chu so de dong diem la dong diem that."""
    return f"""round((r.relevant_months / coalesce(r.raw_months, r.relevant_months) * CASE
            WHEN {lo} > 0 AND coalesce(r.raw_months, r.relevant_months) < {lo}
                THEN coalesce(r.raw_months, r.relevant_months) / {lo}
            WHEN {hi} IS NOT NULL AND coalesce(r.raw_months, r.relevant_months) > {hi}
                THEN greatest(%(floor)s, 1 - (1 - %(floor)s) * (coalesce(r.raw_months, r.relevant_months) - {hi})
                                             / %(decay)s)
            ELSE 1 END)::numeric, 6)"""


_RATIO = """round((r.relevant_months / greatest(coalesce(r.work_months, r.relevant_months), r.relevant_months))::numeric, 4)"""


def _named(cte: str, params) -> tuple[str, dict]:
    """Doi CTE tham so vi tri (%s) sang tham so ten de ghep voi phan con lai."""
    names = {f"p{i}": v for i, v in enumerate(params)}
    parts = cte.replace("%%", "\x00").split("%s")
    if len(parts) - 1 != len(params):
        raise ValueError("so tham so CTE khong khop")
    text = "".join(p + (f"%(p{i})s" if i < len(params) else "") for i, p in enumerate(parts))
    return text.replace("\x00", "%%"), names


def _ranked(cur, scope, sql_body: str, extra: dict):
    cte, params = scope
    text, named = _named(cte, params)
    return cur.execute(text + sql_body, {**named, **extra}).fetchall()


def jd_to_cvs(cur, scope, limit, jd_key, min_conf, rng=None):
    query = cur.execute("""
        SELECT q.target_groups, m.min_years, m.max_years, m.level_rank
        FROM jd_query q LEFT JOIN jd_meta m USING (jd_id, version)
        WHERE (q.jd_id, q.version) = (%s, %s)""", jd_key).fetchone()
    groups = query["target_groups"] if query else []
    targets = [g["group"] for g in groups if g["conf"] >= min_conf]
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
