"""Bước 2.2, nhánh Semantic: xếp CV / JD theo độ giống vector (cosine) với vector của bên kia.

Bắt được những CV viết khác chữ nhưng cùng nội dung ("xây dựng API" vs "developed RESTful services").
- Kho nhỏ (<= `exact_below` CV) hoặc chiều CV -> JD: so chính xác với từng vector.
- Kho lớn: dùng chỉ mục HNSW của pgvector để tìm gần đúng rất nhanh, rồi sắp lại kết quả cho đúng thứ tự.
`<=>` là toán tử khoảng cách cosine của pgvector: điểm = 1 - khoảng cách.
"""

from psycopg import sql


def search(cur, scope, limit, dense, settings, *, reverse, n_pool):
    """`dense`: vector của bên hỏi; `reverse=True`: chiều CV -> JD. Trả về (các dòng {item_id, score}, lý do bỏ qua)."""
    if dense is None:
        return [], "no_query_vector"
    cte, params = scope
    if reverse:
        source = "eligible e JOIN jd_vector v ON (v.jd_id, v.version) = (e.item_id, e.version)"
        item_id = "e.item_id"
        where = ""
    else:
        source = "cv_vector v"
        item_id = "v.cv_id"
        where = "AND (SELECT true FROM eligible e WHERE e.item_id = v.cv_id)"

    if reverse or n_pool <= settings.exact_below:
        if not reverse:
            source = "eligible e JOIN cv_vector v ON v.cv_id = e.item_id"
            where = ""
        # "distance + 0": cộng 0 để PostgreSQL KHÔNG dùng chỉ mục HNSW (gần đúng) mà so chính xác từng dòng.
        query = cte + f""",
            distances AS (
                SELECT {item_id} AS item_id, v.dense <=> %s::halfvec AS distance
                FROM {source} WHERE l2_norm(v.dense) > 0
            )
            SELECT item_id, 1 - distance AS score FROM distances
            ORDER BY distance + 0, item_id LIMIT %s
            """
    else:
        # HNSW ở chế độ relaxed_order có thể trả thứ tự hơi lệch -> lấy tập kết quả rồi sắp lại theo cosine và mã.
        query = cte + f""",
            neighbors AS MATERIALIZED (
                SELECT {item_id} AS item_id, v.dense <=> %s::halfvec AS distance
                FROM {source} WHERE l2_norm(v.dense) > 0 {where}
                ORDER BY distance FETCH FIRST %s ROWS WITH TIES
            )
            SELECT item_id, 1 - distance AS score FROM neighbors
            ORDER BY distance + 0, item_id LIMIT %s
            """
        with cur.connection.transaction(force_rollback=True):
            cur.execute(sql.SQL("SET LOCAL hnsw.ef_search = {}").format(sql.Literal(settings.hnsw.ef_search)))
            cur.execute(sql.SQL("SET LOCAL hnsw.iterative_scan = {}").format(sql.Literal(settings.hnsw.iterative_scan)))
            rows = cur.execute(query, (*params, dense, limit, limit)).fetchall()
        return rows, None
    return cur.execute(query, (*params, dense, limit)).fetchall(), None
