"""Bước 4: đọc kết quả đã chấm của một cặp và dựng lời giải thích khi được hỏi (không dựng sẵn cho mọi cặp).

Lời giải thích được lưu đệm trong cột `explanation_json`. Khoá đệm gồm phiên bản mẫu, thời điểm CV được sửa, phiên bản
KB và mã băm cấu hình: một trong các thứ đó đổi thì dựng lại.
"""

import hashlib
from uuid import UUID

from psycopg.types.json import Jsonb

from cvmatch.shared.settings import RerankSettings, load_settings
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness, SkillRelations
from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
from cvmatch.stage4_explain.for_candidate import build_candidate_analysis
from cvmatch.stage4_explain.build_explanation import VERSION, title_status
from cvmatch.stage4_explain.project_requirement import project_status
from cvmatch.stage4_explain.for_hr import build_hr_explanation
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus, load_criteria
from cvmatch.stage3_score_and_rank import step2_bertscore
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import load_cv_facts
from cvmatch.stage3_score_and_rank.step5_ranker_model import Contributions
from cvmatch.stage3_score_and_rank.step4_features import level_gap
from cvmatch.stage3_score_and_rank.step4_job_relevance import dictionary_relevance, job_relevance, role_targets, span_jobs
from cvmatch.stage3_score_and_rank.step3_responsibility_status import load_span_meta
from cvmatch.stage2_find_candidates.find_candidates import QueryNotFound


def explain_from_run(db_connection, run_id, item_id, *, settings=None, matcher=None, force=False, direction=None) -> dict:
    """Lời giải thích của cặp `item_id` trong lượt chấm `run_id` (đọc đệm nếu còn đúng; `force=True` dựng lại)."""
    settings = settings or load_settings()
    try:
        run_id = str(UUID(str(run_id)))
    except ValueError as exc:
        raise QueryNotFound("khong tim thay run") from exc
    row = db_connection.execute("""
        SELECT r.direction, r.config_json, r.degraded, s.gated, s.score, s.band, s.cap_applied, s.model, s.facts_json,
               s.explanation_json, f.features_json, cv.updated_at, cv.ontology_version
        FROM rerank_run r JOIN rerank_result s USING (run_id)
        JOIN rerank_feature f USING (run_id, item_id)
        JOIN cv ON cv.cv_id = (s.facts_json->>'cv_id')::uuid AND cv.status <> 'deleted'
        WHERE r.run_id = %s AND s.item_id = %s 
        """, (run_id, str(item_id))).fetchone()
    if row is None or (direction and row["direction"] != direction):
        raise QueryNotFound("khong tim thay cap rerank v2")

    saved = row["config_json"]
    facts = row["facts_json"]
    jd_id, cv_id = facts.get("jd_id") or saved.get("jd_id"), facts["cv_id"]
    ontology = matcher.snapshot.ontology_version if matcher is not None else row["ontology_version"]
    fingerprint = f"{VERSION}/{row['updated_at']}/{ontology}/{settings.config_dir}/{settings.config_hash()}"
    key = hashlib.sha256(f"{run_id}/{item_id}/{fingerprint}".encode()).hexdigest()
    explanations = row["explanation_json"] or {}
    cached = explanations.get(VERSION) or (explanations if row["model"] is None else None)
    if not force and cached and (cached.get("cache_key") == key or
                                 (row["model"] is None and "text" in cached)):
        return cached
    if matcher is None:
        matcher = SkillMatcher(load_snapshot_db(db_connection, row["ontology_version"]))
    if row["model"] is None:      # kết quả cũ, lưu trước khi có định dạng hiện tại
        return _explain_saved_result(row, settings, matcher, jd_id, key)

    version = facts["jd_version"]

    # dùng đúng cấu hình rerank / BERTScore của lượt chấm (cấu hình hiện tại có thể đã đổi)
    settings = settings.model_copy(update={
        "rerank": RerankSettings.model_validate(saved["rerank"]),
        "bertscore": type(settings.bertscore).model_validate(saved["bertscore"]),
    })
    criteria = load_criteria(db_connection, jd_id, version)
    for criterion in criteria:
        criterion.critical |= criterion.criterion_id in saved.get("critical_criteria", ())
    statuses = {r["criterion_id"]: CriterionStatus(**r) for r in db_connection.execute(
        "SELECT criterion_id, status, value, evidence FROM rerank_criterion WHERE run_id = %s AND item_id = %s",
        (run_id, str(item_id)))}
    spans = load_span_meta(db_connection, [cv_id]).get(cv_id, {})
    rev = saved.get("token_revs", {}).get(jd_id)
    jd_tokens, cv_tokens, scores = {}, {}, None
    jobs, relevance = {}, None
    role_rel = RoleGroupRelatedness.from_config(matcher.snapshot, settings.retrieve.role)
    title, experiences, gap = None, None, None
    cv_skills = []
    degraded = row["model"] == "L"
    # Tính lại BERTScore cho riêng cặp này để có chi tiết từng token (phần tô màu), vì bước 3 không lưu chi tiết đó
    if rev and not degraded:
        jd_tokens = step2_bertscore.load_jd_tokens(db_connection, jd_id, version, rev)
        cv_tokens = step2_bertscore.load_cv_tokens(db_connection, [cv_id], rev).get(cv_id, {})
        scored_types = {"responsibility", "domain"} if row["direction"] == "jd_to_cv" else {"responsibility"}
        ids = [c.criterion_id for c in criteria if c.type in scored_types and c.criterion_id in jd_tokens
               and len(jd_tokens[c.criterion_id].emb)]
        blocks = {sid: block for sid, block in cv_tokens.items() if sid in spans or sid.startswith("title:E")}
        scores = step2_bertscore.score_top_k(jd_tokens, ids, {cv_id: blocks},
                                           title_last_n=settings.rerank.timeline.title_last_n,
                                           level_words=step2_bertscore.title_level_words(settings, matcher.snapshot))[cv_id]
        cv_facts = load_cv_facts(db_connection, [cv_id], settings=settings)[cv_id]
        experiences, cv_skills = cv_facts.experiences, cv_facts.skill_evidence
        title = next((c for c in criteria if c.type == "title_level"), None)
        targets = role_targets(title, (c for c in criteria if c.type == "experience_relevant"))
        jobs = span_jobs(experiences)
        jd_title = title.text_raw if title else None
        # Để hiển thị: lấy mức cao hơn giữa độ giống chức danh và nhóm nghề, vì "Product Owner" viết khác "Business
        # Analyst" nhưng đã được tính vào số tháng đúng nghề ngay bên dưới.
        by_title = job_relevance(experiences, scores, targets, role_rel, settings, jd_title,
                                 [c.criterion_id for c in criteria if c.type == "responsibility"])
        by_group = dictionary_relevance(experiences, targets, role_rel, jd_title)
        relevance = {idx: max(value, by_group.get(idx, 0.0)) for idx, value in by_title.items()}
        gap = level_gap(criteria, cv_facts, saved["ref_ym"], settings=settings, role_rel=role_rel)
    if title is None:
        title = next((c for c in criteria if c.type == "title_level"), None)
    stored = statuses.get(title.criterion_id) if title is not None else None
    # Bước 3 lưu dòng chức danh là "không rõ" (chỉ dùng title_match làm feature): suy trạng thái từ nhóm nghề của các
    # công việc / dự án để lời giải thích có câu về chức danh
    if title is not None and (stored is None or (stored.status == "unknown" and not stored.value)):
        if experiences is None:
            cv_facts = load_cv_facts(db_connection, [cv_id], settings=settings)[cv_id]
            experiences, cv_skills = cv_facts.experiences, cv_facts.skill_evidence
        derived = title_status(title, experiences, role_rel, _missing_title_skill(title, cv_skills, matcher))
        if derived is not None and all(ev["span_id"] in spans for ev in derived.evidence):
            statuses[title.criterion_id] = derived
    if experiences is not None:
        _check_projects(criteria, statuses, spans, experiences, title, role_rel, matcher)
    inputs = dict(settings=settings, scores=scores, jd_tokens=jd_tokens, cv_tokens=cv_tokens, matcher=matcher,
                  degraded=degraded, jobs=jobs, relevance=relevance)
    if row["direction"] == "cv_to_jd":
        out = build_candidate_analysis(criteria, statuses, spans, **inputs, band=row["band"],
                                       cap_applied=row["cap_applied"])
    else:
        contrib = facts.get("contrib_top", {})
        out = build_hr_explanation(
            criteria, statuses, spans, **inputs, score=row["score"], band=row["band"],
            cap_applied=row["cap_applied"], features=row["features_json"], level_gap=gap,
            contrib_top=Contributions(tuple(contrib.get("pos", [])), tuple(contrib.get("neg", []))))
    band = row["band"]
    out.update(cv_id=cv_id, jd_id=jd_id, score=row["score"], band=band,
               band_label=getattr(settings.explain.band_labels, band), cap_applied=row["cap_applied"],
               gated=bool(row["gated"]), degraded=row["degraded"], cache_key=key)
    db_connection.execute("""
        UPDATE rerank_result SET explanation_json = jsonb_set(COALESCE(explanation_json, '{}'::jsonb), %s, %s)
        WHERE run_id = %s AND item_id = %s
        """, ([VERSION], Jsonb(out), run_id, str(item_id)))
    return out


def _missing_title_skill(title, cv_skills, matcher):
    """Tên công nghệ nêu trong chức danh của tin ("Lập trình viên Flutter") mà CV không có; None nếu có hoặc tin không nêu."""
    relations = SkillRelations(matcher.snapshot)
    wanted = [c for c in title.object_concepts if relations.types.get(c) == "technology"]
    if not wanted or any(relations.relation(w, e.concept_id) in ("same", "parent") for w in wanted for e in cv_skills):
        return None
    return matcher.snapshot.skills[wanted[0]].name


def _check_projects(criteria, statuses, spans, experiences, title, role_rel, matcher):
    """Dòng "có dự án cá nhân / đồ án": lấy trạng thái từ mục Dự án của CV thay cho độ giống câu."""
    def is_same_role(experience):
        status = title_status(title, [experience], role_rel) if title is not None else None
        return status is not None and status.status == "met"

    def name(skill_id):
        skill = matcher.snapshot.skills.get(skill_id)
        return skill.name if skill is not None else skill_id

    for criterion in criteria:
        status = project_status(criterion, experiences, is_same_role, name)
        if status is not None and all(ev["span_id"] in spans for ev in status.evidence):
            statuses[criterion.criterion_id] = status


def _explain_saved_result(row, settings, matcher, jd_id, key):
    """Giải thích kết quả cũ (định dạng trước đây): chỉ có điểm và danh sách kỹ năng đã có / thiếu."""
    facts = row["facts_json"]
    skills = facts.get("skill_facts", {})
    names = matcher.snapshot.skills
    states = [(v["skill"], "met") for v in skills.get("met", [])]
    states += [(v["required"], "partial") for v in skills.get("partial", [])]
    states += [(v, "unknown") for v in skills.get("missing", [])]
    criteria = [Criterion(f"S{i:02}", "skill_group", True, text_raw=names[sid].name if sid in names else sid)
                for i, (sid, _) in enumerate(states, 1)]
    statuses = {c.criterion_id: CriterionStatus(c.criterion_id, state)
                for c, (_, state) in zip(criteria, states)}
    high, mid = row["config_json"].get("rerank", {}).get("score", {}).get("bands", (80, 60))
    score = row["score"]
    band = "high" if score >= high else "mid" if score >= mid else "low"
    if row["direction"] == "cv_to_jd":
        out = build_candidate_analysis(criteria, statuses, {}, settings=settings, matcher=matcher, band=band)
    else:
        out = build_hr_explanation(criteria, statuses, {}, settings=settings, matcher=matcher, score=score,
                                   band=band, cap_applied=row["cap_applied"])
    return dict(out, cv_id=facts["cv_id"], jd_id=jd_id, score=score, band=band,
                band_label=getattr(settings.explain.band_labels, band), cap_applied=row["cap_applied"], cache_key=key)
