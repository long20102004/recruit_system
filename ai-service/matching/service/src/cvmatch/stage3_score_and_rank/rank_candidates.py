"""Bước 3 (điều phối): chấm điểm và xếp hạng ứng viên cho một JD (hoặc JD cho một CV), rồi lưu kết quả.

Thứ tự trong `_rank`:
    1. lấy danh sách cần chấm: từ bước 2 (tìm ứng viên), hoặc danh sách được truyền vào
    2. đọc tiêu chí JD (step: criteria.load_criteria) và dữ liệu CV (step1_load_cv_facts)
    3. tính BERTScore từ vector token đã lưu (step2_bertscore); lỗi / quá thời gian -> dùng model dự phòng L
    4. trạng thái từng tiêu chí (step3_criterion_status, step3_responsibility_status)
    5. 12 feature (step4_features)
    6. LightGBM -> điểm thô (step5_ranker_model) -> điểm 0-100, nhóm, cổng bắt buộc, thứ tự (step6_final_score)
    7. lưu vào các bảng rerank_run, rerank_result, rerank_feature, rerank_criterion

Hai hàm công khai: `rerank_jd_to_cvs` (HR tìm ứng viên) và `rerank_cv_to_jds` (gợi ý việc làm).
"""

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
from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness, SkillRelations
from cvmatch.shared.ai_models import get_encoder
from cvmatch.shared.bertscore.stored_tokens import token_matrix_version
from cvmatch.stage3_score_and_rank.criteria import CriterionStatus, load_criteria_many
from cvmatch.stage3_score_and_rank import step2_bertscore
from cvmatch.stage3_score_and_rank.step3_criterion_status import status_of_structured_criteria
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import load_cv_facts, raw_terms_for
from cvmatch.stage3_score_and_rank.step4_features import FeatureRow, compute_features
from cvmatch.stage3_score_and_rank.step5_ranker_model import Contributions, Ranker
from cvmatch.stage3_score_and_rank.step3_responsibility_status import SpanMeta, apply_named_skills, responsibility_status
from cvmatch.stage3_score_and_rank.feature_list import Model
from cvmatch.stage3_score_and_rank.step6_final_score import Scored, sort_results, final_score
from cvmatch.stage2_find_candidates.find_candidates import RetrievalResult, retrieve_cv_to_jds, retrieve_jd_to_cvs

_LOG = logging.getLogger(__name__)
# Luồng riêng chạy BERTScore để có thể bỏ ngang khi quá `timeout_s` (luồng chính không bị treo)
_BERT_WORKERS = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rerank-bert")


@dataclass(frozen=True)
class PairResult:
    """Kết quả chấm của một cặp JD - CV."""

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
    """Kết quả của một lượt chấm."""

    run_id: str | None
    retrieve_run_id: str | None
    model: Model                       # "F" (bình thường) hoặc "L" (dự phòng khi BERTScore lỗi)
    model_rev: str
    degraded: str | None               # lý do chạy chế độ dự phòng, vd "bertscore_unavailable"
    timings: dict[str, float]          # thời gian từng bước (giây)
    results: list[PairResult]          # mọi cặp đã chấm, theo thứ hạng
    top: list[PairResult]              # N cặp đầu trả cho người dùng
    retrieval: RetrievalResult | None
    criteria: dict


def rerank_jd_to_cvs(db_connection, settings, snapshot, jd_id, *, cv_ids=None, mode="sourcing", K=None, N=None,
                     include_cv_ids=None, exclude_cv_ids=None, hard_filters=None, reference_month=None,
                     persist=True, encoder=None, views=None, only_recommendable=False,
                     critical_criteria=(), bertscore_device=None) -> RerankResult:
    """Chấm các CV truyền vào (`cv_ids`), hoặc K ứng viên đầu từ bước 2. Trả N kết quả đầu trong `top`."""
    return _rank(db_connection, settings, snapshot, str(jd_id), cv_ids, mode, K, N, reference_month, persist, encoder,
                dict(mode=mode, include_cv_ids=include_cv_ids, exclude_cv_ids=exclude_cv_ids,
                     hard_filters=hard_filters, views=views, only_recommendable=only_recommendable),
                critical_criteria, bertscore_device=bertscore_device)


def rerank_cv_to_jds(db_connection, settings, snapshot, cv_id, *, jd_ids=None, K=None, N=None,
                     include_jd_ids=None, exclude_jd_ids=None, hard_filters=None, reference_month=None,
                     persist=True, encoder=None, views=None, require_recommendable=True) -> RerankResult:
    """Chấm các JD truyền vào (`jd_ids`), hoặc K JD đầu từ bước 2."""
    return _rank(db_connection, settings, snapshot, str(cv_id), jd_ids, "cv_to_jd", K, N, reference_month, persist, encoder,
                dict(include_jd_ids=include_jd_ids, exclude_jd_ids=exclude_jd_ids, hard_filters=hard_filters, views=views,
                     require_recommendable=require_recommendable))


def token_version_for(settings, embed_model):
    """Phiên bản vector token tương ứng một model (giống `token_matrix_version` nhưng không cần encoder)."""
    bertscore_settings, rerank_settings = settings.bertscore, settings.rerank
    return f"{embed_model}/L{bertscore_settings.layer}/{rerank_settings.bertscore.max_tokens}/mask{int(bertscore_settings.mask_numbers)}/alias{int(bertscore_settings.canonicalize_aliases)}"


def prewarm_tokens(url: str, settings, *, jd_ids=None, cv_ids=None, workers: int = 16) -> int:
    """Nap san token vao `step2_bertscore.TOKENS` bang nhieu ket noi; khong truyen id = moi JD dang mo va CV dang dung."""
    everything = jd_ids is None and cv_ids is None
    with connect(url) as db_connection:
        jobs = [("jd", r["jd_id"], r["version"], r["embed_model"]) for r in db_connection.execute(
            "SELECT jd_id, version, embed_model FROM jd WHERE is_latest AND ((%s AND status = 'open') OR jd_id = ANY(%s))",
            (everything, jd_ids or [])).fetchall()]
        jobs += [("cv", r["cv_id"], None, r["embed_model"]) for r in db_connection.execute(
            "SELECT cv_id::text AS cv_id, embed_model FROM cv WHERE is_latest AND status = 'active'"
            " AND (%s OR cv_id = ANY(%s::uuid[]))", (everything, cv_ids or [])).fetchall()]

    def load(part):
        done = 0
        with connect(url) as db_connection:
            for kind, item, version, embed_model in part:
                rev = token_version_for(settings, embed_model)
                blocks = (step2_bertscore.load_jd_tokens_many(db_connection, {item: version}, rev) if kind == "jd"
                          else step2_bertscore.load_cv_tokens(db_connection, [item], rev))
                done += bool(blocks.get(item))
        return done

    parts = [p for p in (jobs[i::workers] for i in range(workers)) if p]
    with ThreadPoolExecutor(max_workers=max(1, len(parts))) as ex:
        return sum(ex.map(load, parts))


def latest_jds(db_connection, ids):
    """Mã JD -> dòng của bản mới nhất (version + bộ phiên bản)."""
    return {r["jd_id"]: r for r in db_connection.execute(
        "SELECT jd_id, version, embed_model, ontology_version, pipeline_version"
        " FROM jd WHERE is_latest AND jd_id = ANY(%s)", (ids,))}


def document_similarities(db_connection, pairs):
    """Feature document_similarity: cosine giữa vector cả CV và vector cả JD, tính bằng pgvector. Khác model -> None."""
    if not pairs:
        return {}
    return {r["item_id"]: r["similarity"] for r in db_connection.execute("""
        SELECT p.item_id,
               CASE WHEN l2_norm(c.dense) > 0 AND l2_norm(j.dense) > 0 AND c.embed_model = j.embed_model
                    THEN 1 - (c.dense <=> j.dense) END AS similarity
        FROM unnest(%s::text[], %s::text[], %s::int[], %s::uuid[])
             AS p(item_id, jd_id, version, cv_id)
        LEFT JOIN cv_vector c ON c.cv_id = p.cv_id
        LEFT JOIN jd_vector j ON j.jd_id = p.jd_id AND j.version = p.version
        """, tuple(map(list, zip(*pairs))))}


def _compute_bertscore(db_connection, settings, snapshot, jds, pairs, criteria, encoder, repair_ids, timings,
                       device=None):
    """Đọc vector token và tính BERTScore cho mọi cặp, trong giới hạn `timeout_s` giây.

    Quá thời gian -> ném TimeoutError, nơi gọi chuyển sang model dự phòng L. Trả về
    ({mã JD: {cv_id: CvScores}}, {mã JD: phiên bản vector token}).
    """
    if not pairs:
        return {}, {}
    rerank_settings = settings.rerank
    start = perf_counter()
    deadline = start + rerank_settings.bertscore.timeout_s

    def remaining():
        """Số giây còn lại; hết thì ném TimeoutError."""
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
        with db_connection.transaction():
            # đặt giới hạn thời gian cho câu SQL bằng thời gian còn lại, để đọc database chậm cũng không vượt hạn
            previous = db_connection.execute("SHOW statement_timeout").fetchone()["statement_timeout"]
            by_model = {}
            for jd_id in scopes:
                by_model.setdefault(jds[jd_id]["embed_model"], []).append(jd_id)
            for embed_model, jd_ids in by_model.items():      # moi ban encoder doc mot lan, khong doc tung JD
                rev = token_version_for(settings, embed_model)
                db_connection.execute("SELECT set_config('statement_timeout', %s, true)",
                             (f"{max(1, int(remaining() * 1000))}ms",))
                jd_tokens = step2_bertscore.load_jd_tokens_many(db_connection, {j: jds[j]["version"] for j in jd_ids}, rev,
                                                               tick=remaining)
                remaining()
                ct = step2_bertscore.load_cv_tokens(db_connection, all_cv_ids, rev, tick=remaining)
                wanted = dict.fromkeys(cv for j in jd_ids for cv in scopes[j])
                missing = [cv for cv in wanted if cv in repair_ids and cv not in ct]
                if missing:
                    remaining()
                    _repair_tokens(db_connection, settings, snapshot, embed_model, rev, encoder, missing, ct)
                for jd_id in jd_ids:
                    jobs[jd_id] = (jd_tokens[jd_id], step2_bertscore.scored_ids(criteria[jd_id]),
                                   {cv: ct[cv] for cv in scopes[jd_id] if cv in ct})
                remaining()
            db_connection.execute("SELECT set_config('statement_timeout', %s, true)", (previous,))
    finally:
        timings["token_read"] = perf_counter() - start

    start = perf_counter()
    level_words = step2_bertscore.title_level_words(settings, snapshot)
    try:
        def score_jobs():
            out = {}
            for jd_id, (jt, crit_ids, ct) in jobs.items():
                remaining()
                out[jd_id] = step2_bertscore.score_top_k(
                    jt, crit_ids, ct, title_last_n=rerank_settings.timeline.title_last_n, device=device, level_words=level_words)
            return out

        future = _BERT_WORKERS.submit(score_jobs)
        try:
            scores = future.result(timeout=remaining())
            remaining()
        finally:
            future.cancel()
    finally:
        timings["bertscore"] = perf_counter() - start
    return scores, {jd_id: token_version_for(settings, jds[jd_id]["embed_model"]) for jd_id in scopes}


def _repair_tokens(db_connection, settings, snapshot, embed_model, rev, encoder, missing, tokens):
    """CV thiếu vector token: tính ngay nếu có encoder đúng model, rồi đọc lại."""
    if encoder is None:
        expected = settings.models.embed.key
        if embed_model not in (expected, f"fake-{expected}"):
            return
        encoder = get_encoder(settings, fake=embed_model != expected)
    bertscore_settings, rerank_settings = settings.bertscore, settings.rerank
    if token_matrix_version(encoder, bertscore_settings.layer, rerank_settings.bertscore.max_tokens, mask_numbers=bertscore_settings.mask_numbers,
                       canonicalize=bertscore_settings.canonicalize_aliases) == rev:
        step2_bertscore.ensure_cv_tokens(db_connection, missing, rev, encoder, settings, SkillMatcher(snapshot))
        tokens.update(step2_bertscore.load_cv_tokens(db_connection, missing, rev))


def _rank(db_connection, settings, snapshot, query_id, item_ids, mode, K, N, reference_month, persist, encoder,
          filters, critical_criteria=(), *, bertscore_device=None):
    """Phần chung của hai chiều (xem thứ tự các bước ở đầu file).

    `K`: số ứng viên lấy từ bước 2 để chấm; `N`: số kết quả trả về; `item_ids`: danh sách cần chấm (None = lấy từ
    bước 2); `critical_criteria`: mã tiêu chí recruiter đánh dấu "không có là loại" cho riêng lượt này.
    """
    started = perf_counter()
    rerank_settings, retrieve = settings.rerank, settings.retrieve
    if mode not in ("sourcing", "applicant", "cv_to_jd"):
        raise ValueError(f"mode khong hop le: {mode}")
    if (K is not None and K < 1) or (N is not None and N < 0):
        raise ValueError("can K > 0 va N >= 0")
    limit = K if K is not None else getattr(retrieve.modes, mode).K
    n = (rerank_settings.reverse_N if mode == "cv_to_jd" else rerank_settings.N) if N is None else N
    reference_month = reference_month or date.today().strftime("%Y-%m")
    reverse = mode == "cv_to_jd"
    direction = "cv_to_jd" if reverse else "jd_to_cv"
    timings = dict.fromkeys(("retrieve", "token_read", "bertscore", "statuses", "features", "model"), 0.0)
    owns_transaction = db_connection.info.transaction_status == TransactionStatus.IDLE
    with db_connection.transaction():
        if owns_transaction:       # mọi câu đọc trong lượt này thấy cùng một trạng thái database
            db_connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        # 1) danh sách cần chấm
        start = perf_counter()
        retrieved = None
        if item_ids is None:
            fn = retrieve_cv_to_jds if reverse else retrieve_jd_to_cvs
            retrieved = fn(db_connection, settings, snapshot, query_id, K=K, persist=persist, **filters)
            item_ids = [c["item_id"] for c in retrieved.candidates]
            bypass_max = retrieve.modes.applicant.bypass_max
            if mode == "applicant" and bypass_max is not None and len(set(filters["include_cv_ids"])) <= bypass_max:
                n = len(item_ids)        # nhóm đã nộp đơn nhỏ: trả về toàn bộ
        else:
            item_ids = list(dict.fromkeys(str(i) if reverse else str(UUID(str(i))) for i in item_ids))
            if K is not None:
                item_ids = item_ids[:K]
        timings["retrieve"] = perf_counter() - start
        retrieval = {c["item_id"]: {**c, "config_hash": retrieved.config_hash}
                     for c in retrieved.candidates} if retrieved else {}
        # 2) tiêu chí JD + dữ liệu CV. Mỗi cặp: (mã kết quả, mã JD, phiên bản JD, mã CV)
        start = perf_counter()
        jds = latest_jds(db_connection, item_ids if reverse else [query_id])
        pairs = [(i, i if reverse else query_id, jds[i if reverse else query_id]["version"], query_id if reverse else i)
                 for i in item_ids if (i if reverse else query_id) in jds]
        if len(pairs) != len(item_ids) or (not reverse and query_id not in jds):
            raise LookupError("khong tim thay JD moi nhat trong pool")
        criteria = load_criteria_many(db_connection, {key: row["version"] for key, row in jds.items()})
        critical_ids = set(critical_criteria)
        for rows in criteria.values():
            for criterion in rows:
                criterion.critical |= criterion.criterion_id in critical_ids
        cv_ids = [query_id] if reverse else item_ids
        all_criteria = [c for rows in criteria.values() for c in rows]
        facts = load_cv_facts(db_connection, cv_ids, raw_terms=raw_terms_for(all_criteria), settings=settings)
        if len(facts) != len(cv_ids):
            raise LookupError("khong tim thay CV trong pool")
        similarities = document_similarities(db_connection, pairs)
        timings["statuses"] = perf_counter() - start

        # 3) BERTScore (lỗi -> model dự phòng L)
        degraded = None
        model: Model = "F"
        # CV có câu / chức danh mà thiếu vector token thì được tính bù (chỉ khi lượt này có lưu kết quả)
        repair_ids = {cv for cv, f in facts.items() if any(
            e.title_raw and e.kind in ("job", "intern") or any(b.span_id for b in e.bullets)
            for e in f.experiences
        )} if persist else set()
        try:
            bert, revs = _compute_bertscore(db_connection, settings, snapshot, jds, pairs, criteria, encoder,
                                            repair_ids, timings, device=bertscore_device)
        except Exception:
            _LOG.warning("BERTScore v2 unavailable", exc_info=True)
            bert, revs = {}, {}
            model, degraded = rerank_settings.ranker.fallback, "bertscore_unavailable"

        # 4) trạng thái từng tiêu chí
        start = perf_counter()
        role_rel = RoleGroupRelatedness.from_config(snapshot, retrieve.role)
        skill_rel = SkillRelations(snapshot)
        statuses, spans = {}, {}
        for item, jd, _, cv in pairs:
            cs = criteria[jd]
            st = status_of_structured_criteria(cs, facts[cv], settings=settings, snapshot=snapshot, reference_month=reference_month,
                             role_rel=role_rel, skill_rel=skill_rel)
            if model == "F":
                if cv not in spans:
                    spans[cv] = {b.span_id: SpanMeta(b.span_id, b.text_raw, b.has_negation)
                                 for e in facts[cv].experiences for b in e.bullets if b.span_id}
                st.update(responsibility_status(cs, bert[jd].get(cv), spans[cv], settings=settings))
                apply_named_skills(cs, st, lambda sid: snapshot.skills[sid].name if sid in snapshot.skills else sid)
            for c in cs:
                if c.criterion_id not in st:
                    st[c.criterion_id] = CriterionStatus(c.criterion_id, "unknown")
            statuses[item] = st
        timings["statuses"] += perf_counter() - start

        # 5) feature
        start = perf_counter()
        features = [compute_features(criteria[jd], facts[cv], bert.get(jd, {}).get(cv), statuses[item], reference_month,
                            settings=settings, role_rel=role_rel, skill_rel=skill_rel, dense_similarity=similarities[item],
                            bert_error=bool(degraded)) for item, jd, _, cv in pairs]
        timings["features"] = perf_counter() - start
        # 6) model -> điểm -> thứ tự
        start = perf_counter()
        ranker = Ranker.load(settings.config_dir / rerank_settings.ranker.model_dir, model, rerank_settings.ranker.model_rev)
        predictions = ranker.predict(features)
        scored = sort_results([final_score(item, p.raw_score, ranker.calibration, criteria[jd], statuses[item],
                              high=rerank_settings.bands.high, mid=rerank_settings.bands.mid, gate=rerank_settings.gate)
                        for (item, jd, _, _), p in zip(pairs, predictions)])
        by_item = {item: (jd, version, cv, f, p.contrib_top)
                   for (item, jd, version, cv), f, p in zip(pairs, features, predictions)}
        results = []
        for s in scored:
            jd, version, cv, f, contrib = by_item[s.item_id]
            results.append(PairResult(jd, version, cv, s, f, statuses[s.item_id], contrib,
                                      retrieval.get(s.item_id, {})))
        timings["model"] = perf_counter() - start
        timings["total"] = perf_counter() - started

        # 7) lưu kết quả
        run_id = str(uuid4()) if persist else None
        retrieve_id = retrieved.run_id if retrieved else str(uuid4()) if persist else None
        out = RerankResult(run_id, retrieve_id, model, rerank_settings.ranker.model_rev, degraded, timings, results, results[:n], retrieved, criteria)
        if persist:
            config = {"mode": mode, "K": limit if retrieved else len(item_ids), "ref_ym": reference_month,
                      "rerank": rerank_settings.model_dump(mode="json"), "bertscore": settings.bertscore.model_dump(mode="json"),
                      "feature_schema": ranker.feature_schema, "token_revs": revs,
                      "critical_criteria": sorted(critical_ids)}
            with transaction(db_connection) as cur:
                if retrieved is None:       # chấm danh sách truyền vào: vẫn ghi một lượt match_run để nối kết quả
                    query = (db_connection.execute("SELECT version, embed_model, ontology_version, pipeline_version"
                                          " FROM cv WHERE cv_id = %s", (query_id,)).fetchone() if reverse
                             else jds[query_id])
                    insert_rows(cur, "match_run",
                                ("run_id", "direction", "query_id", "query_version", "config_json", "config_hash",
                                 "k", "n_pool", "ontology_version", "pipeline_version", "embed_model"),
                                [(retrieve_id, direction, query_id, query["version"],
                                  Jsonb({"mode": mode, "source": "given_ids"}), settings.config_hash(), len(item_ids),
                                  len(item_ids), query["ontology_version"], query["pipeline_version"],
                                  query["embed_model"])])
                _persist(cur, settings, out, direction, n, config)
    return out


def _persist(cur, settings, out, direction, n, config):
    """Ghi lượt chấm và kết quả từng cặp (điểm, feature, trạng thái tiêu chí) để giải thích đọc lại sau."""
    run_id = out.run_id
    insert_rows(cur, "rerank_run",
                ("run_id", "retrieve_run_id", "direction", "n", "config_json", "config_hash", "bertscore_config",
                 "rerank_config_version", "timings_json", "model_rev", "degraded"),
                [(run_id, out.retrieve_run_id, direction, n, Jsonb(config), settings.config_hash(),
                  settings.bertscore.key(), settings.rerank.version, Jsonb(out.timings), out.model_rev, out.degraded)])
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
