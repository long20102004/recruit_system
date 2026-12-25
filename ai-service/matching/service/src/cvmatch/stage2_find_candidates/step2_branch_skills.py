"""Bước 2.2, nhánh Skill: xếp CV theo mức phủ các nhóm kỹ năng BẮT BUỘC của JD.

    điểm = trung bình qua các nhóm bắt buộc của: bằng chứng tốt nhất trong nhóm

Mỗi nhóm là "A hoặc B" (đạt một là đủ) nên lấy bằng chứng CAO NHẤT trong nhóm; các nhóm với nhau là "và" nên lấy
trung bình. Mức bằng chứng (bảng `cv_skill_evidence` tính sẵn ở bước 1): 1,0 dùng trong công việc · 0,8 có kỹ năng con
dùng trong công việc (JD cần Spring, CV có Spring Boot) · 0,6 chỉ liệt kê.

Ví dụ: JD cần {Java}, {MySQL hoặc PostgreSQL}, {Docker}; CV dùng Java trong công việc, liệt kê PostgreSQL, không có
Docker -> (1,0 + 0,6 + 0) / 3 = 0,53.

Kỹ năng không có trong KB (`raw_term`) được tìm bằng tìm kiếm toàn văn của PostgreSQL trên chữ của CV.
"""

from collections.abc import Iterable

from psycopg.types.json import Jsonb


def coverage(groups: Iterable[Iterable[float]]) -> float:
    """Bản Python của công thức điểm (dùng cho test): mỗi nhóm lấy max, rồi lấy trung bình các nhóm."""
    best = [max(options, default=0.0) for options in groups]
    return sum(best) / len(best) if best else 0.0


def jd_to_cvs(cur, scope, limit, jd_key, snapshot, symbols, levels):
    """Chiều JD -> CV. Trả về (các dòng {item_id, score, tie}, lý do bỏ qua hoặc None)."""
    groups = cur.execute("""
        SELECT group_no, fields->'options' AS options FROM jd_criterion
        WHERE (jd_id, version) = (%s, %s) AND type = 'skill_group' AND required
        """, jd_key).fetchall()
    if not groups:
        return [], "no_required_skill_groups"

    # Danh sách (nhóm, kỹ năng) cần tìm, kèm các kỹ năng con của mỗi kỹ năng (tính 0,8 nếu dùng trong công việc)
    concepts, raw = [], []
    children = {}
    for skill in snapshot.skills.values():
        for parent in skill.parents:
            children.setdefault(parent, []).append(skill.skill_id)
    for group in groups:
        group_no = group["group_no"]
        for option in group["options"]:
            if concept := option.get("concept_id"):
                concepts.append({"group_no": group_no, "concept_id": concept, "child": False})
                concepts.extend({"group_no": group_no, "concept_id": child, "child": True}
                                for child in children.get(concept, ()))
            elif term := option.get("raw_term"):
                raw.append({"group_no": group_no, "term": symbols.apply(term)})

    cte, params = scope
    # postings: mỗi dòng là (CV, nhóm, mức bằng chứng) từ ba nguồn: bảng bằng chứng kỹ năng, chữ công việc, chữ kỹ năng
    # group_scores: mỗi (CV, nhóm) lấy mức cao nhất; điểm CV = tổng / số nhóm; "tie" = số nhóm đạt mức 1,0 (phá hoà)
    rows = cur.execute(cte + """,
        raw_queries AS (
            SELECT group_no, phraseto_tsquery('simple', term) AS query
            FROM jsonb_to_recordset(%s) AS r(group_no int, term text)
        ),
        postings AS (
            SELECT p.cv_id AS item_id, o.group_no,
                   CASE WHEN o.child THEN %s::numeric ELSE p.level::numeric END AS ev
            FROM jsonb_to_recordset(%s) AS o(group_no int, concept_id text, child boolean)
            JOIN cv_skill_evidence p USING (concept_id) JOIN eligible e ON e.item_id = p.cv_id
            WHERE NOT o.child OR p.level = 1.0
            UNION ALL
            SELECT t.cv_id, r.group_no, %s::numeric
            FROM raw_queries r JOIN cv_text_search t ON t.tsv_work @@ r.query
            JOIN eligible e ON e.item_id = t.cv_id
            UNION ALL
            SELECT t.cv_id, r.group_no, %s::numeric
            FROM raw_queries r JOIN cv_text_search t ON t.tsv_skills @@ r.query
            JOIN eligible e ON e.item_id = t.cv_id
        ), group_scores AS (
            SELECT item_id, group_no, max(ev) AS ev FROM postings GROUP BY item_id, group_no
        )
        SELECT item_id, sum(ev) / %s AS score, count(*) FILTER (WHERE ev = 1.0) AS tie FROM group_scores
        GROUP BY item_id HAVING sum(ev) > 0
        ORDER BY score DESC, tie DESC, item_id LIMIT %s
        """, (*params, Jsonb(raw), levels.kb_child_work, Jsonb(concepts),
              levels.work, levels.listed_only, len({g["group_no"] for g in groups}), limit)).fetchall()
    return rows, None


_REQUIRED = """,
    required AS MATERIALIZED (
        SELECT e.item_id, e.version, c.group_no, c.fields
        FROM eligible e JOIN jd_criterion c ON (c.jd_id, c.version) = (e.item_id, e.version)
        WHERE c.type = 'skill_group' AND c.required
    ),
    raw_options AS (
        SELECT item_id, group_no, opt->>'raw_term' AS term
        FROM required CROSS JOIN LATERAL jsonb_array_elements(fields->'options') AS opt
        WHERE opt ? 'raw_term'
    )
    """


def cv_to_jds(cur, scope, limit, cv_id, snapshot, symbols, levels):
    """Chiều CV -> JD: cùng công thức, mỗi JD có bộ nhóm bắt buộc riêng."""
    concepts = cur.execute(
        "SELECT concept_id, level FROM cv_skill_evidence WHERE cv_id = %s", (cv_id,)
    ).fetchall()
    evidence = {row["concept_id"]: round(row["level"], 1) for row in concepts}
    for row in concepts:
        skill = snapshot.skills.get(row["concept_id"])
        if row["level"] == 1.0 and skill:
            for parent in skill.parents:
                evidence[parent] = max(evidence.get(parent, 0), levels.kb_child_work)

    cte, params = scope
    terms = cur.execute(cte + _REQUIRED + "SELECT DISTINCT term FROM raw_options", params).fetchall()
    raw = [{"term": row["term"], "normalized": symbols.apply(row["term"])} for row in terms]
    rows = cur.execute(cte + _REQUIRED + """,
        raw_scores AS (
            SELECT r.term,
                   CASE WHEN t.tsv_work @@ q.query THEN %s::numeric
                        WHEN t.tsv_skills @@ q.query THEN %s::numeric END AS ev
            FROM jsonb_to_recordset(%s) AS r(term text, normalized text)
            CROSS JOIN LATERAL (SELECT phraseto_tsquery('simple', r.normalized) AS query) q
            CROSS JOIN cv_text_search t WHERE t.cv_id = %s
        ),
        postings AS (
            SELECT r.item_id, r.group_no, x.level::numeric AS ev
            FROM jsonb_each_text(%s) AS x(concept_id, level)
            JOIN jd_skill_requirement p ON p.concept_id = x.concept_id AND p.required
            JOIN required r ON (r.item_id, r.version, r.group_no) = (p.jd_id, p.version, p.group_no)
            UNION ALL
            SELECT r.item_id, r.group_no, s.ev FROM raw_options r JOIN raw_scores s USING (term)
            WHERE s.ev IS NOT NULL
        ), group_scores AS (
            SELECT item_id, group_no, max(ev) AS ev FROM postings GROUP BY item_id, group_no
        ), group_counts AS (
            SELECT item_id, count(DISTINCT group_no) AS n FROM required GROUP BY item_id
        )
        SELECT item_id, sum(ev) / n AS score, count(*) FILTER (WHERE ev = 1.0) AS tie
        FROM group_scores JOIN group_counts USING (item_id)
        GROUP BY item_id, n HAVING sum(ev) > 0
        ORDER BY score DESC, tie DESC, item_id LIMIT %s
        """, (*params, levels.work, levels.listed_only, Jsonb(raw), cv_id, Jsonb(evidence), limit)).fetchall()
    return rows, None
