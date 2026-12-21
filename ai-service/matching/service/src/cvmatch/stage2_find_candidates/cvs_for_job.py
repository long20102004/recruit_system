"""M1 sourcing hoac M2 ung vien da nop."""

from functools import partial
from typing import Literal

from cvmatch.shared.text_tools.word_lists import LexiconsV2
from cvmatch.stage2_find_candidates.find_candidates import QueryNotFound, _run
from cvmatch.stage2_find_candidates import step2_branch_role as branch_role
from cvmatch.stage2_find_candidates import step2_branch_skills as branch_skill
from cvmatch.stage2_find_candidates.step1_eligibility_filter import VERSION_KEYS, eligible_cv


def retrieve_jd_to_cvs(conn_or_pool, settings, snapshot, jd_id, *, mode: Literal["sourcing", "applicant"] = "sourcing",
                       K=None, include_cv_ids=None, exclude_cv_ids=None, hard_filters=None,
                       persist=True, views=None, only_recommendable=False):
    """Tra CV du dieu kien cung bo phien ban voi JD moi nhat."""
    if mode not in ("sourcing", "applicant"):
        raise ValueError(f"mode khong hop le: {mode}")
    include = set(include_cv_ids) if include_cv_ids is not None else None
    if mode == "applicant" and include is None:
        raise ValueError("applicant can include_cv_ids")
    exclude = set(exclude_cv_ids or ())
    config = settings.retrieve
    bypass = (mode == "applicant" and config.modes.applicant.bypass_max is not None
              and len(include) <= config.modes.applicant.bypass_max)

    def prepare(cur, config):
        query = cur.execute("""
            SELECT j.version, j.ontology_version, j.pipeline_version, j.embed_model,
                   CASE WHEN l2_norm(v.dense) > 0 THEN v.dense::text END AS dense
            FROM jd j LEFT JOIN jd_vector v USING (jd_id, version)
            WHERE j.jd_id = %s AND j.is_latest
            """, (str(jd_id),)).fetchone()
        if query is None:
            raise QueryNotFound(f"khong co JD {jd_id}")
        versions = tuple(query[key] for key in VERSION_KEYS)
        scope = eligible_cv(versions, mode, include, exclude, hard_filters or {}, only_recommendable)
        jd_key = (str(jd_id), query["version"])
        role = partial(branch_role.jd_to_cvs, jd_key=jd_key, min_conf=config.role.min_group_confidence,
                       rng=config.role.target_range)

        def skill(cur, scope, limit):
            symbols = LexiconsV2.from_config(settings).symbols
            return branch_skill.jd_to_cvs(cur, scope, limit, jd_key, snapshot, symbols, config.skill.evidence_level)

        unknown = set()
        if include:
            cte, args = eligible_cv(versions, "applicant", include, (), {}, False)
            unknown = set(map(str, include)) - {str(row["item_id"]) for row in cur.execute(
                cte + " SELECT item_id FROM eligible", args)}
        return query, scope, role, skill, None, unknown

    return _run(conn_or_pool, settings, snapshot, jd_id, mode, prepare, K=K, bypass=bypass, persist=persist, views=views)
