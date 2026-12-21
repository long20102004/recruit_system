"""Cosine tren halfvec, quet chinh xac hoac HNSW co loc truoc LIMIT."""

from psycopg import sql


def search(cur, scope, limit, dense, settings, *, reverse, n_pool):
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
        # Cong 0 de ORDER BY khong khop toan tu sap xep cua HNSW.
        query = cte + f""",
            distances AS (
                SELECT {item_id} AS item_id, v.dense <=> %s::halfvec AS distance
                FROM {source} WHERE l2_norm(v.dense) > 0
            )
            SELECT item_id, 1 - distance AS score FROM distances
            ORDER BY distance + 0, item_id LIMIT %s
            """
    else:
        # relaxed_order co the tra lech thu tu. Sap lai tap HNSW theo cosine va ID.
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
