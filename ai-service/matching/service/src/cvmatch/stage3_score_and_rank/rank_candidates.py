"""Dieu phoi va luu ket qua rerank v2 cho ca hai chieu."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import date
import logging
from time import perf_counter
from uuid import UUID, uuid4

from psycopg.pq import TransactionStatus
from psycopg.types.json import Jsonb

from cvmatch.shared.database import connect, insert_rows, transaction
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.knowledge_base.relatedness import RoleRelV2, SkillRelations
from cvmatch.shared.ai_models import get_encoder
from cvmatch.shared.bertscore.stored_tokens import model_rev as token_model_rev
from cvmatch.stage3_score_and_rank.criteria import CriterionStatus, load_criteria_many
from cvmatch.stage3_score_and_rank import step2_bertscore as bertscore_core
from cvmatch.stage3_score_and_rank.step3_criterion_status import hard_status
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import load_cv_facts, raw_terms_for
from cvmatch.stage3_score_and_rank.step4_features import FeatureRow, extract
from cvmatch.stage3_score_and_rank.step5_ranker_model import Contributions, Ranker
from cvmatch.stage3_score_and_rank.step3_responsibility_status import SpanMeta, responsibility_status
from cvmatch.stage3_score_and_rank.feature_list import Model
from cvmatch.stage3_score_and_rank.step6_final_score import Scored, order, score
from cvmatch.stage2_find_candidates.find_candidates import RetrieveResultV2, retrieve_cv_to_jds, retrieve_jd_to_cvs

_LOG = logging.getLogger(__name__)
_BERT_WORKERS = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rerank-bert")


@dataclass(frozen=True)
class PairResult:
    jd_id: str
    jd_version: int
    cv_id: str
    scored: Scored
    features: FeatureRow
    criteria: dict[str, CriterionStatus]
    contrib_top: Contributions
    retrieval: dict


@dataclass(frozen=True)
class RerankResult:
    run_id: str | None
    retrieve_run_id: str | None
    model: Model
    model_rev: str
    degraded: str | None
    timings: dict[str, float]
    results: list[PairResult]
    top: list[PairResult]
    retrieval: RetrieveResultV2 | None
    criteria: dict


def rerank_jd_to_cvs(conn, cfg, snapshot, jd_id, *, cv_ids=None, mode="sourcing", K=None, N=None,
                     include_cv_ids=None, exclude_cv_ids=None, hard_filters=None, ref_ym=None,
                     persist=True, encoder=None, views=None, only_recommendable=False,
                     critical_criteria=(), bertscore_device=None) -> RerankResult:
    """Cham danh sach CV truyen vao hoac Top K tu retrieval v2."""
    return _run(conn, cfg, snapshot, str(jd_id), cv_ids, mode, K, N, ref_ym, persist, encoder,
                dict(mode=mode, include_cv_ids=include_cv_ids, exclude_cv_ids=exclude_cv_ids,
                     hard_filters=hard_filters, views=views, only_recommendable=only_recommendable),
                critical_criteria, bertscore_device=bertscore_device)


def rerank_cv_to_jds(conn, cfg, snapshot, cv_id, *, jd_ids=None, K=None, N=None,
                     include_jd_ids=None, exclude_jd_ids=None, hard_filters=None, ref_ym=None,
                     persist=True, encoder=None, views=None, require_recommendable=True) -> RerankResult:
    """Cham danh sach JD truyen vao hoac Top K tu retrieval v2."""
    return _run(conn, cfg, snapshot, str(cv_id), jd_ids, "cv_to_jd", K, N, ref_ym, persist, encoder,
                dict(include_jd_ids=include_jd_ids, exclude_jd_ids=exclude_jd_ids, hard_filters=hard_filters, views=views,
                     require_recommendable=require_recommendable))


def _token_rev(cfg, embed_model):
    bs, rv = cfg.bertscore, cfg.rerank
    return f"{embed_model}/L{bs.layer}/{rv.bertscore.max_tokens}/mask{int(bs.mask_numbers)}/alias{int(bs.canonicalize_aliases)}"


def prewarm_tokens(url: str, cfg, *, jd_ids=None, cv_ids=None, workers: int = 16) -> int:
    """Nap san token vao `bertscore_core.TOKENS` bang nhieu ket noi; khong truyen id = moi JD dang mo va CV dang dung."""
    everything = jd_ids is None and cv_ids is None
    with connect(url) as conn:
        jobs = [("jd", r["jd_id"], r["version"], r["embed_model"]) for r in conn.execute(
            "SELECT jd_id, version, embed_model FROM jd WHERE is_latest AND ((%s AND status = 'open') OR jd_id = ANY(%s))",
            (everything, jd_ids or [])).fetchall()]
        jobs += [("cv", r["cv_id"], None, r["embed_model"]) for r in conn.execute(
            "SELECT cv_id::text AS cv_id, embed_model FROM cv WHERE is_latest AND status = 'active'"
            " AND (%s OR cv_id = ANY(%s::uuid[]))", (everything, cv_ids or [])).fetchall()]

    def load(part):
        done = 0
        with connect(url) as conn:
            for kind, item, version, embed_model in part:
                rev = _token_rev(cfg, embed_model)
                blocks = (bertscore_core.load_jd_tokens_many(conn, {item: version}, rev) if kind == "jd"
                          else bertscore_core.load_cv_tokens(conn, [item], rev))
                done += bool(blocks.get(item))
        return done

    parts = [p for p in (jobs[i::workers] for i in range(workers)) if p]
    with ThreadPoolExecutor(max_workers=max(1, len(parts))) as ex:
        return sum(ex.map(load, parts))


def _latest_jds(conn, ids):
    return {r["jd_id"]: r for r in conn.execute(
        "SELECT jd_id, version, embed_model, ontology_version, pipeline_version"
        " FROM jd WHERE is_latest AND jd_id = ANY(%s)", (ids,))}


def _cosines(conn, pairs):
    if not pairs:
        return {}
    return {r["item_id"]: r["similarity"] for r in conn.execute("""
        SELECT p.item_id,
               CASE WHEN l2_norm(c.dense) > 0 AND l2_norm(j.dense) > 0 AND c.embed_model = j.embed_model
                    THEN 1 - (c.dense <=> j.dense) END AS similarity
        FROM unnest(%s::text[], %s::text[], %s::int[], %s::uuid[])
             AS p(item_id, jd_id, version, cv_id)
        LEFT JOIN cv_vector c ON c.cv_id = p.cv_id
        LEFT JOIN jd_vector j ON j.jd_id = p.jd_id AND j.version = p.version
        """, tuple(map(list, zip(*pairs))))}


def _bert(conn, cfg, snapshot, jds, pairs, criteria, encoder, repair_ids, timings, device=None):
    if not pairs:
        return {}, {}
    rv = cfg.rerank
    start = perf_counter()
    deadline = start + rv.bertscore.timeout_s

    def remaining():
        left = deadline - perf_counter()
        if left <= 0:
            raise TimeoutError("BERTScore vuot timeout_s")
        return left

    jobs = {}
    scopes = {}
    for _, jd_id, _, cv_id in pairs:
        scopes.setdefault(jd_id, []).append(cv_id)
    all_cv_ids = list(dict.fromkeys(cv for _, _, _, cv in pairs))
    try:
        with conn.transaction():
            previous = conn.execute("SHOW statement_timeout").fetchone()["statement_timeout"]
            by_model = {}
            for jd_id in scopes:
                by_model.setdefault(jds[jd_id]["embed_model"], []).append(jd_id)
            for embed_model, jd_ids in by_model.items():      # moi ban encoder doc mot lan, khong doc tung JD
                rev = _token_rev(cfg, embed_model)
                conn.execute("SELECT set_config('statement_timeout', %s, true)",
                             (f"{max(1, int(remaining() * 1000))}ms",))
                jd_tokens = bertscore_core.load_jd_tokens_many(conn, {j: jds[j]["version"] for j in jd_ids}, rev,
                                                               tick=remaining)
                remaining()
                ct = bertscore_core.load_cv_tokens(conn, all_cv_ids, rev, tick=remaining)
                wanted = dict.fromkeys(cv for j in jd_ids for cv in scopes[j])
                missing = [cv for cv in wanted if cv in repair_ids and cv not in ct]
                if missing:
                    remaining()
                    _repair_tokens(conn, cfg, snapshot, embed_model, rev, encoder, missing, ct)
                for jd_id in jd_ids:
                    jobs[jd_id] = (jd_tokens[jd_id], bertscore_core.scored_ids(criteria[jd_id]),
                                   {cv: ct[cv] for cv in scopes[jd_id] if cv in ct})
                remaining()
            conn.execute("SELECT set_config('statement_timeout', %s, true)", (previous,))
    finally:
        timings["token_read"] = perf_counter() - start

    start = perf_counter()
    level_words = bertscore_core.title_level_words(cfg, snapshot)
    try:
        def score_jobs():
            out = {}
            for jd_id, (jt, crit_ids, ct) in jobs.items():
                remaining()
                out[jd_id] = bertscore_core.score_top_k(
                    jt, crit_ids, ct, title_last_n=rv.timeline.title_last_n, device=device, level_words=level_words)
            return out

        future = _BERT_WORKERS.submit(score_jobs)
        try:
            scores = future.result(timeout=remaining())
            remaining()
        finally:
            future.cancel()
    finally:
        timings["bertscore"] = perf_counter() - start
    return scores, {jd_id: _token_rev(cfg, jds[jd_id]["embed_model"]) for jd_id in scopes}


def _repair_tokens(conn, cfg, snapshot, embed_model, rev, encoder, missing, tokens):
    if encoder is None:
        expected = cfg.models.embed.key
        if embed_model not in (expected, f"fake-{expected}"):
            return
        encoder = get_encoder(cfg, fake=embed_model != expected)
    bs, rv = cfg.bertscore, cfg.rerank
    if token_model_rev(encoder, bs.layer, rv.bertscore.max_tokens, mask_numbers=bs.mask_numbers,
                       canonicalize=bs.canonicalize_aliases) == rev:
        bertscore_core.ensure_cv_tokens(conn, missing, rev, encoder, cfg, SkillMatcher(snapshot))
        tokens.update(bertscore_core.load_cv_tokens(conn, missing, rev))


def _run(conn, cfg, snapshot, query_id, item_ids, mode, K, N, ref_ym, persist, encoder, filters,
         critical_criteria=(), *, bertscore_device=None):
    t0 = perf_counter()
    rv, retrieve = cfg.rerank, cfg.retrieve
    if mode not in ("sourcing", "applicant", "cv_to_jd"):
        raise ValueError(f"mode khong hop le: {mode}")
    if (K is not None and K < 1) or (N is not None and N < 0):
        raise ValueError("can K > 0 va N >= 0")
    limit = K if K is not None else getattr(retrieve.modes, mode).K
    n = (rv.reverse_N if mode == "cv_to_jd" else rv.N) if N is None else N
    ref_ym = ref_ym or date.today().strftime("%Y-%m")
    reverse = mode == "cv_to_jd"
    direction = "cv_to_jd" if reverse else "jd_to_cv"
    timings = dict.fromkeys(("retrieve", "token_read", "bertscore", "statuses", "features", "model"), 0.0)
    owns_transaction = conn.info.transaction_status == TransactionStatus.IDLE
    with conn.transaction():
        if owns_transaction:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        start = perf_counter()
        retrieved = None
        if item_ids is None:
            fn = retrieve_cv_to_jds if reverse else retrieve_jd_to_cvs
            retrieved = fn(conn, cfg, snapshot, query_id, K=K, persist=persist, **filters)
            item_ids = [c["item_id"] for c in retrieved.candidates]
            bypass_max = retrieve.modes.applicant.bypass_max
            if mode == "applicant" and bypass_max is not None and len(set(filters["include_cv_ids"])) <= bypass_max:
                n = len(item_ids)
        else:
            item_ids = list(dict.fromkeys(str(i) if reverse else str(UUID(str(i))) for i in item_ids))
            if K is not None:
                item_ids = item_ids[:K]
        timings["retrieve"] = perf_counter() - start
        retrieval = {c["item_id"]: {**c, "config_hash": retrieved.config_hash}
                     for c in retrieved.candidates} if retrieved else {}
        start = perf_counter()
        jds = _latest_jds(conn, item_ids if reverse else [query_id])
        pairs = [(i, i if reverse else query_id, jds[i if reverse else query_id]["version"], query_id if reverse else i)
                 for i in item_ids if (i if reverse else query_id) in jds]
        if len(pairs) != len(item_ids) or (not reverse and query_id not in jds):
            raise LookupError("khong tim thay JD moi nhat trong pool")
        criteria = load_criteria_many(conn, {key: row["version"] for key, row in jds.items()})
        critical_ids = set(critical_criteria)
        for rows in criteria.values():
            for criterion in rows:
                criterion.critical |= criterion.criterion_id in critical_ids
        cv_ids = [query_id] if reverse else item_ids
        all_criteria = [c for rows in criteria.values() for c in rows]
        facts = load_cv_facts(conn, cv_ids, raw_terms=raw_terms_for(all_criteria), cfg=cfg)
        if len(facts) != len(cv_ids):
            raise LookupError("khong tim thay CV trong pool")
        similarities = _cosines(conn, pairs)
        timings["statuses"] = perf_counter() - start

        degraded = None
        model: Model = "F"
        repair_ids = {cv for cv, f in facts.items() if any(
            e.title_raw and e.kind in ("job", "intern") or any(b.span_id for b in e.bullets)
            for e in f.experiences
        )} if persist else set()
        try:
            bert, revs = _bert(conn, cfg, snapshot, jds, pairs, criteria, encoder, repair_ids, timings,
                               device=bertscore_device)
        except Exception:
            _LOG.warning("BERTScore v2 unavailable", exc_info=True)
            bert, revs = {}, {}
            model, degraded = rv.ranker.fallback, "bertscore_unavailable"

        start = perf_counter()
        role_rel = RoleRelV2.from_config(snapshot, retrieve.role)
        skill_rel = SkillRelations(snapshot)
        statuses, spans = {}, {}
        for item, jd, _, cv in pairs:
            cs = criteria[jd]
            st = hard_status(cs, facts[cv], cfg=cfg, snapshot=snapshot, ref_ym=ref_ym,
                             role_rel=role_rel, skill_rel=skill_rel)
            if model == "F":
                if cv not in spans:
                    spans[cv] = {b.span_id: SpanMeta(b.span_id, b.text_raw, b.has_negation)
                                 for e in facts[cv].experiences for b in e.bullets if b.span_id}
                st.update(responsibility_status(cs, bert[jd].get(cv), spans[cv], cfg=cfg))
            for c in cs:
                if c.criterion_id not in st:
                    st[c.criterion_id] = CriterionStatus(c.criterion_id, "unknown")
            statuses[item] = st
        timings["statuses"] += perf_counter() - start

        start = perf_counter()
        features = [extract(criteria[jd], facts[cv], bert.get(jd, {}).get(cv), statuses[item], ref_ym,
                            cfg=cfg, role_rel=role_rel, skill_rel=skill_rel, dense_similarity=similarities[item],
                            bert_error=bool(degraded)) for item, jd, _, cv in pairs]
        timings["features"] = perf_counter() - start
        start = perf_counter()
        ranker = Ranker.load(cfg.config_dir / rv.ranker.model_dir, model, rv.ranker.model_rev)
        predictions = ranker.predict(features)
        scored = order([score(item, p.raw_score, ranker.calibration, criteria[jd], statuses[item],
                              high=rv.bands.high, mid=rv.bands.mid, gate=rv.gate)
                        for (item, jd, _, _), p in zip(pairs, predictions)])
        by_item = {item: (jd, version, cv, f, p.contrib_top)
                   for (item, jd, version, cv), f, p in zip(pairs, features, predictions)}
        results = []
        for s in scored:
            jd, version, cv, f, contrib = by_item[s.item_id]
            results.append(PairResult(jd, version, cv, s, f, statuses[s.item_id], contrib,
                                      retrieval.get(s.item_id, {})))
        timings["model"] = perf_counter() - start
        timings["total"] = perf_counter() - t0

        run_id = str(uuid4()) if persist else None
        retrieve_id = retrieved.run_id if retrieved else str(uuid4()) if persist else None
        out = RerankResult(run_id, retrieve_id, model, rv.ranker.model_rev, degraded, timings, results, results[:n], retrieved, criteria)
        if persist:
            config = {"mode": mode, "K": limit if retrieved else len(item_ids), "ref_ym": ref_ym,
                      "rerank": rv.model_dump(mode="json"), "bertscore": cfg.bertscore.model_dump(mode="json"),
                      "feature_schema": ranker.feature_schema, "token_revs": revs,
                      "critical_criteria": sorted(critical_ids)}
            with transaction(conn) as cur:
                if retrieved is None:
                    query = (conn.execute("SELECT version, embed_model, ontology_version, pipeline_version"
                                          " FROM cv WHERE cv_id = %s", (query_id,)).fetchone() if reverse
                             else jds[query_id])
                    insert_rows(cur, "match_run",
                                ("run_id", "direction", "query_id", "query_version", "config_json", "config_hash",
                                 "k", "n_pool", "ontology_version", "pipeline_version", "embed_model"),
                                [(retrieve_id, direction, query_id, query["version"],
                                  Jsonb({"mode": mode, "source": "given_ids"}), cfg.config_hash(), len(item_ids),
                                  len(item_ids), query["ontology_version"], query["pipeline_version"],
                                  query["embed_model"])])
                _persist(cur, cfg, out, direction, n, config)
    return out


def _persist(cur, cfg, out, direction, n, config):
    run_id = out.run_id
    insert_rows(cur, "rerank_run",
                ("run_id", "retrieve_run_id", "direction", "n", "config_json", "config_hash", "bertscore_config",
                 "rerank_config_version", "timings_json", "model_rev", "degraded"),
                [(run_id, out.retrieve_run_id, direction, n, Jsonb(config), cfg.config_hash(),
                  cfg.bertscore.key(), cfg.rerank.version, Jsonb(out.timings), out.model_rev, out.degraded)])
    result_rows, feature_rows, criterion_rows = [], [], []
    for p in out.results:
        s = p.scored
        detail = {"jd_id": p.jd_id, "jd_version": p.jd_version, "cv_id": p.cv_id,
                  "flags": s.flags, "verify_criteria": s.verify_criteria, "probability": s.probability,
                  "feature_schema": config["feature_schema"], "contrib_top": asdict(p.contrib_top),
                  "retrieval": p.retrieval}
        result_rows.append((run_id, s.item_id, s.rank, s.display_score, s.raw_score, s.cap_applied,
                            Jsonb(detail), s.band, s.gated, out.model))
        feature_rows.append((run_id, s.item_id, Jsonb(p.features.values), Jsonb(p.features.missing_reason), s.raw_score))
        criterion_rows.extend((run_id, s.item_id, c.criterion_id, c.status, Jsonb(c.value), Jsonb(c.evidence))
                              for c in p.criteria.values())
    insert_rows(cur, "rerank_result",
                ("run_id", "item_id", "rank", "score", "score_raw", "cap_applied", "facts_json", "band", "gated", "model"),
                result_rows)
    insert_rows(cur, "rerank_feature", ("run_id", "item_id", "features_json", "missing_json", "s_raw"), feature_rows)
    insert_rows(cur, "rerank_criterion", ("run_id", "item_id", "criterion_id", "status", "value", "evidence"),
                criterion_rows)
