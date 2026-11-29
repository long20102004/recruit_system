"""Logic cua sandbox: chay 1 JD + vai CV qua DUNG duong `Services` cua API, roi gom moi chi tiet de hien thi.

Khong co duong code rieng cho test: nap CV / JD, Retrieve, Rerank, Explain deu la ham that cua cvmatch.
Sandbox chi lam them 3 viec:
- doi `jd_id` va email cua moi CV thanh gia tri rieng cho tung lan chay (moi lan chay la ung vien / tin moi,
  khong bi coi la "ban moi" hay "trung" voi lan truoc);
- match bang `include_cv_ids` = dung cac CV vua nap (giong HR xem nguoi da nop, pool <= 300 -> cham het);
- doc lai cac bang `rerank_feature`, `cv_*`, `jd_*` cua lan chay de hien thi tung cau, tung ky nang.
"""

from __future__ import annotations

import copy
import time
import uuid
from decimal import Decimal
from typing import Any

from cvmatch.api.services import Services
from cvmatch.ingest.cv.adapter import unwrap_envelope


def prepare_cv(raw: Any, tag: str, i: int) -> dict:
    """Bo vo `{message, code, data}` (neu dan nguyen phan hoi API) va gan email rieng cho lan chay.

    Email cap goc thang `personal_info.email` (adapter), nen moi CV cua moi lan chay co `candidate_key` va
    `content_hash` rieng. Email bi an danh khi nap nen khong anh huong diem.
    """
    d = unwrap_envelope(copy.deepcopy(raw))
    if not isinstance(d, dict):
        raise ValueError(f"CV #{i + 1} phai la mot object JSON")
    d["email"] = f"sbx-{tag}-{i}@sandbox.local"
    return d


def prepare_jd(raw: Any, tag: str) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("JD phai la mot object JSON")
    d = copy.deepcopy(raw)
    d["jd_id"] = f"SBX-{tag}"
    d["status"] = "open"
    return d


def _num(v: Any) -> Any:
    return float(v) if isinstance(v, Decimal) else v


def _row(r: dict | None) -> dict | None:
    return None if r is None else {k: _num(v) for k, v in r.items()}


def run_compare(svc: Services, jd: Any, cvs: list[tuple[str, Any]], *, ref_ym: str | None = None) -> dict:
    """1 JD + cac CV (label, json) -> ket qua day du theo thu tu CV dau vao."""
    if not cvs:
        raise ValueError("Can it nhat 1 CV")
    tag = uuid.uuid4().hex[:8]
    jd_in = prepare_jd(jd, tag)
    prepared = [(label, prepare_cv(raw, tag, i)) for i, (label, raw) in enumerate(cvs)]
    cfg = svc.cfg
    timings: dict[str, float] = {}

    t = time.perf_counter()
    cv_out = svc.ingest_cvs([(label, d) for label, d in prepared])
    timings["ingest_cv_s"] = time.perf_counter() - t
    t = time.perf_counter()
    jd_out = svc.ingest_jd(jd_in, "sandbox")
    timings["ingest_jd_s"] = time.perf_counter() - t

    result: dict = {
        "tag": tag,
        "config": {"versions": cfg.versions.model_dump(), "features_enabled": list(cfg.rerank.features_enabled),
                   "weights": dict(cfg.rerank.weights), "bands": list(cfg.rerank.score.bands),
                   "encoder": svc.encoder.key()},
        "jd": {"jd_id": jd_out.jd_id, "version": jd_out.version, "status": jd_out.status,
               "warnings": jd_out.warnings, "detail": jd_out.detail},
        "ingest": [{"label": label, "status": o.status, "cv_id": o.cv_id, "flags": list(o.flags),
                    "detail": o.detail} for (label, _), o in zip(prepared, cv_out)],
        "columns": [],
        "warnings": [],
        "timings": timings,
    }
    if jd_out.status not in ("ok", "unchanged") or jd_out.version is None:
        result["error"] = f"Nạp JD thất bại: {jd_out.status}"
        return result
    ok_ids = list(dict.fromkeys(o.cv_id for o in cv_out if o.status in ("ok", "duplicate") and o.cv_id))
    if not ok_ids:
        result["error"] = "Không CV nào nạp được"
        return result

    m = svc.match_jd(jd_out.jd_id, include_cv_ids=ok_ids, ref_ym=ref_ym)
    timings.update(m.timings)
    result["warnings"] = m.warnings
    result["run_id"] = m.run_id
    final = {it.cv_id: it for it in m.final_items}
    names = svc.snapshot.skills
    name = lambda sid: names[sid].name if sid in names else sid  # noqa: E731

    with svc.connect() as conn:
        key = (jd_out.jd_id, jd_out.version)
        jd_row = conn.execute("SELECT warnings, norm_json FROM jd WHERE jd_id=%s AND version=%s", key).fetchone()
        result["jd"].update({
            "meta": _row(conn.execute("SELECT location, work_mode, min_years, max_years, level_rank, role_group,"
                                      " edu_required, school_tags, gpa_min, lang_req FROM jd_meta"
                                      " WHERE jd_id=%s AND version=%s", key).fetchone()),
            "warnings": (jd_row or {}).get("warnings") or jd_out.warnings,
            "skills": [{**_row(r), "name": name(r["skill_id"])} for r in conn.execute(
                "SELECT skill_id, required, w_imp, group_id, source, raw_text FROM jd_skill"
                " WHERE jd_id=%s AND version=%s ORDER BY required DESC, w_imp DESC, skill_id", key)],
            "responsibilities": [_row(r) for r in conn.execute(
                "SELECT idx, text_raw, is_generic FROM jd_responsibility WHERE jd_id=%s AND version=%s ORDER BY idx",
                key)],
            "requirements": [_row(r) for r in conn.execute(
                "SELECT idx, text_raw, kind FROM jd_requirement_item WHERE jd_id=%s AND version=%s ORDER BY idx",
                key)],
        })
        details = {r["item_id"]: r for r in conn.execute(
            "SELECT item_id, detail_json, missing_json, s_raw, gate_cap FROM rerank_feature WHERE run_id=%s",
            (m.run_id,))}
        bullets = {str(r["bullet_id"]): _row(r) for r in conn.execute(
            "SELECT bullet_id, cv_id::text AS cv_id, section, item_idx, pos, text_raw, has_negation, is_coursework"
            " FROM cv_bullet WHERE cv_id = ANY(%s::uuid[])", (ok_ids,))}
        summaries = {(r["cv_id"], f"summary[{r['idx']}]"): _row(r) for r in conn.execute(
            "SELECT cv_id::text AS cv_id, idx, text_raw, has_negation, is_coursework FROM cv_summary_sentence"
            " WHERE cv_id = ANY(%s::uuid[])", (ok_ids,))}
        metas = {r["cv_id"]: _row(r) for r in conn.execute(
            "SELECT cv_id::text AS cv_id, location, years_experience, intern_months, level_rank, level_source,"
            " role_group, major_group, n_bullets FROM cv_meta WHERE cv_id = ANY(%s::uuid[])", (ok_ids,))}
        cv_flags = {r["cv_id"]: list(r["flags"] or []) for r in conn.execute(
            "SELECT cv_id::text AS cv_id, flags FROM cv WHERE cv_id = ANY(%s::uuid[])", (ok_ids,))}
        exps: dict[str, list] = {}
        for r in conn.execute(
                "SELECT cv_id::text AS cv_id, idx, kind, title_raw, role_group, role_group_conf, role_group_src,"
                " start_ym, end_ym, is_current, months, dates_quality FROM cv_experience"
                " WHERE cv_id = ANY(%s::uuid[]) ORDER BY idx", (ok_ids,)):
            exps.setdefault(r["cv_id"], []).append(_row(r))
        skills: dict[str, list] = {}
        for r in conn.execute(
                "SELECT cv_id::text AS cv_id, skill_id, ev, source_field, evidence_snippet, last_used FROM cv_skill"
                " WHERE cv_id = ANY(%s::uuid[]) ORDER BY ev DESC, skill_id", (ok_ids,)):
            skills.setdefault(r["cv_id"], []).append({**_row(r), "name": name(r["skill_id"])})

    def evidence(cv_id: str, ev_id: str | None) -> dict | None:
        if ev_id is None:
            return None
        if ev_id in bullets:
            return bullets[ev_id]
        if (cv_id, ev_id) in summaries:
            return {**summaries[(cv_id, ev_id)], "section": "summary"}
        return {"text_raw": None, "section": ev_id}                # vd source_field "skills[2]"

    def sentences(cv_id: str, rows: list[dict]) -> list[dict]:
        out = []
        for d in rows:
            ev_id = d.get("evidence_id") or (str(d["bullet_id"]) if d.get("bullet_id") is not None else None)
            out.append({**d, "evidence": evidence(cv_id, ev_id)})
        return out

    weights = cfg.rerank.weights
    wsum = sum(weights.get(f, 0) for f in cfg.rerank.features_enabled)
    for (label, _), o in zip(prepared, cv_out):
        col: dict = {"label": label, "cv_id": o.cv_id, "ingest_status": o.status, "ingest_flags": list(o.flags),
                     "ingest_detail": o.detail}
        it = final.get(o.cv_id) if o.cv_id else None
        if it is None:
            result["columns"].append(col)
            continue
        det = details.get(o.cv_id) or {}
        dj = det.get("detail_json") or {}
        feats = it.features.model_dump()
        enabled = list(cfg.rerank.features_enabled)
        complete = all(feats.get(f) is not None for f in enabled)
        expl = svc.explain(m.run_id, o.cv_id)
        col.update({
            "rank": it.rank, "score": it.score, "score_raw": it.score_raw, "gate_cap": it.gate_cap,
            "cap_applied": it.cap_applied, "band": expl.get("band"), "band_label": expl.get("band_label"),
            "flags": list(it.flags), "cv_flags": cv_flags.get(o.cv_id, []),
            "features": feats, "missing": dict(it.missing),
            # S_raw = sum w_f f / sum w_f (f bat). Dong gop = 100 w_f f / sum w_f: chi chinh xac khi khong feature
            # nao thieu (khi thieu, rerank dien gia tri theo chinh sach `missing` - xem score_raw).
            "contrib": ({f: round(100 * weights.get(f, 0) * feats[f] / wsum, 2) for f in enabled}
                        if complete and wsum > 0 else None),
            "skills": {
                "met": [{"skill_id": s.skill, "name": name(s.skill), "ev": s.ev, "evidence_id": s.evidence_id,
                         "evidence": evidence(o.cv_id, s.evidence_id)} for s in it.skill_facts.met],
                "partial": [{"required": p.required, "required_name": name(p.required), "found": p.found,
                             "found_name": name(p.found), "relation": p.relation} for p in it.skill_facts.partial],
                "missing": [{"skill_id": s, "name": name(s)} for s in it.skill_facts.missing],
            },
            "resp": sentences(o.cv_id, dj.get("resp_detail") or []),
            "req": sentences(o.cv_id, dj.get("req_detail") or []),
            "experience_facts": it.experience_facts.model_dump(),
            "gaps": list(it.gaps),
            "explain": expl.get("text"),
            "meta": metas.get(o.cv_id),
            "experiences": exps.get(o.cv_id, []),
            "cv_skills": skills.get(o.cv_id, []),
        })
        result["columns"].append(col)
    return result
