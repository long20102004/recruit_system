"""Bước 2, chiều CV -> JD: gợi ý các JD đang mở cho một ứng viên (chỉ khi ứng viên đã đồng ý nhận gợi ý)."""

from functools import partial
from uuid import UUID

from cvmatch.shared.text_tools.word_lists import Lexicons
from cvmatch.stage2_find_candidates.find_candidates import QueryNotFound, run_retrieval
from cvmatch.stage2_find_candidates import step2_branch_role as branch_role
from cvmatch.stage2_find_candidates import step2_branch_skills as branch_skill
from cvmatch.stage2_find_candidates.step1_eligibility_filter import VERSION_KEYS, eligible_jd


def retrieve_cv_to_jds(conn_or_pool, settings, snapshot, cv_id, *, K=None, include_jd_ids=None,
                       exclude_jd_ids=None, hard_filters=None, persist=True, views=None, require_recommendable=True):
    """JD đang mở phù hợp với CV, cùng bộ phiên bản. Số JD ít nên vector JD luôn được so chính xác từng cái."""
    try:
        cv_id = UUID(str(cv_id))
    except ValueError as exc:
        raise QueryNotFound(f"khong co CV {cv_id}") from exc
    include = None if include_jd_ids is None else {str(j) for j in include_jd_ids}
    exclude = {str(j) for j in exclude_jd_ids or ()}

    def prepare(cur, config):
        """Đọc CV, dựng điều kiện loại cứng và hai hàm nhánh Role / Skill cho CV này."""
        query = cur.execute("""
            SELECT c.version, c.ontology_version, c.pipeline_version, c.embed_model, c.recommendable,
                   CASE WHEN l2_norm(v.dense) > 0 THEN v.dense::text END AS dense
            FROM cv c LEFT JOIN cv_vector v USING (cv_id)
            WHERE c.cv_id = %s AND c.status = 'active' AND c.is_latest
            """, (cv_id,)).fetchone()
        if query is None:
            raise QueryNotFound(f"khong co CV active, is_latest {cv_id}")
        scope = eligible_jd(tuple(query[key] for key in VERSION_KEYS), include, exclude, hard_filters or {})
        role = partial(branch_role.cv_to_jds, cv_id=cv_id, min_conf=config.role.min_group_confidence,
                       rng=config.role.target_range)

        def skill(cur, scope, limit):
            symbols = Lexicons.from_config(settings).symbols
            return branch_skill.cv_to_jds(cur, scope, limit, cv_id, snapshot, symbols, config.skill.evidence_level)

        unknown = set()
        if include:
            cte, args = eligible_jd(tuple(query[key] for key in VERSION_KEYS), include, (), {})
            unknown = include - {row["item_id"] for row in cur.execute(cte + " SELECT item_id FROM eligible", args)}
        blocked = "cv_not_recommendable" if require_recommendable and not query["recommendable"] else None
        return query, scope, role, skill, blocked, unknown

    return run_retrieval(conn_or_pool, settings, snapshot, cv_id, "cv_to_jd", prepare,
                         K=K, bypass=False, persist=persist, views=views)
