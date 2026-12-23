"""Logic của sandbox: chạy 1 JD + vài CV qua ĐÚNG đường `MatchingService` của API, rồi gom mọi chi tiết để hiển thị.

Không có đường code riêng cho thử nghiệm: nạp CV / JD, tìm, chấm, giải thích đều là hàm thật của cvmatch.
Sandbox chỉ làm thêm 3 việc:
- đổi `jd_id` và email của mỗi CV thành giá trị riêng cho từng lần chạy (mỗi lần là ứng viên / tin mới, không bị coi là
  "bản mới" hay "trùng" với lần trước);
- match với `include_cv_ids` = đúng các CV vừa nạp (giống HR xem người đã nộp, nhóm <= 300 -> chấm hết);
- đọc lại các bảng `rerank_feature`, `cv_*`, `jd_*` của lần chạy để hiển thị từng câu, từng kỹ năng.
"""

from __future__ import annotations

import copy
import time
import uuid
from decimal import Decimal
from typing import Any

from cvmatch.web_api.matching_service import MatchingService
from cvmatch.stage1_prepare_documents.cv.step01_unwrap_input import unwrap_envelope
from cvmatch.stage3_score_and_rank.feature_list import FEATURES_F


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


def run_compare(svc: MatchingService, jd: Any, cvs: list[tuple[str, Any]], *, reference_month: str | None = None) -> dict:
    """1 JD + cac CV (label, json) -> ket qua day du theo thu tu CV dau vao."""
    if not cvs:
        raise ValueError("Can it nhat 1 CV")
    tag = uuid.uuid4().hex[:8]
    jd_in = prepare_jd(jd, tag)
    prepared = [(label, prepare_cv(raw, tag, i)) for i, (label, raw) in enumerate(cvs)]
    settings = svc.settings
    timings: dict[str, float] = {}

    t = time.perf_counter()
    cv_out = svc.ingest_cvs([(label, d) for label, d in prepared])
    timings["ingest_cv_s"] = time.perf_counter() - t
    t = time.perf_counter()
    jd_out = svc.ingest_jd(jd_in, "sandbox")
    timings["ingest_jd_s"] = time.perf_counter() - t

    result: dict = {
        "tag": tag,
        "config": {"versions": settings.versions.model_dump(), "features_enabled": list(FEATURES_F),
                   "model_rev": settings.rerank.ranker.model_rev, "bands": settings.rerank.bands.model_dump(),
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

    m = svc.match_jd(jd_out.jd_id, include_cv_ids=ok_ids, reference_month=reference_month)
    timings.update(m.timings)
    result["warnings"] = m.warnings
    result["run_id"] = m.run_id
    result["degraded"] = m.degraded
    result["jd"]["criteria"] = svc.jd_criteria(jd_out.jd_id)["criteria"]
    items = {it["cv_id"]: it for it in m.items}
    final = {it.cv_id: it for it in m.final_items}
    names = svc.snapshot.skills
    name = lambda sid: names[sid].name if sid in names else sid  # noqa: E731

    with svc.connect() as db_connection:
        key = (jd_out.jd_id, jd_out.version)
        jd_row = db_connection.execute("SELECT warnings, norm_json FROM jd WHERE jd_id=%s AND version=%s", key).fetchone()
        result["jd"].update({
            "meta": _row(db_connection.execute("SELECT location, work_mode, min_years, max_years, level_rank, role_group,"
                                      " edu_required, school_tags, gpa_min, lang_req FROM jd_meta"
                                      " WHERE jd_id=%s AND version=%s", key).fetchone()),
            "warnings": (jd_row or {}).get("warnings") or jd_out.warnings,
        })
        metas = {r["cv_id"]: _row(r) for r in db_connection.execute(
            "SELECT cv_id::text AS cv_id, location, years_experience, intern_months, level_rank, level_source,"
            " role_group, major_group, n_bullets FROM cv_meta WHERE cv_id = ANY(%s::uuid[])", (ok_ids,))}
        cv_flags = {r["cv_id"]: list(r["flags"] or []) for r in db_connection.execute(
            "SELECT cv_id::text AS cv_id, flags FROM cv WHERE cv_id = ANY(%s::uuid[])", (ok_ids,))}
        exps: dict[str, list] = {}
        for r in db_connection.execute(
                "SELECT cv_id::text AS cv_id, idx, kind, title_raw, role_group, role_group_conf, role_group_src,"
                " start_ym, end_ym, is_current, months, dates_quality FROM cv_experience"
                " WHERE cv_id = ANY(%s::uuid[]) ORDER BY idx", (ok_ids,)):
            exps.setdefault(r["cv_id"], []).append(_row(r))
        skills: dict[str, list] = {}
        for r in db_connection.execute(
                "SELECT cv_id::text AS cv_id, skill_id, ev, source_field, evidence_snippet, last_used FROM cv_skill"
                " WHERE cv_id = ANY(%s::uuid[]) ORDER BY ev DESC, skill_id", (ok_ids,)):
            skills.setdefault(r["cv_id"], []).append({**_row(r), "name": name(r["skill_id"])})

    for (label, _), o in zip(prepared, cv_out):
        col: dict = {"label": label, "cv_id": o.cv_id, "ingest_status": o.status, "ingest_flags": list(o.flags),
                     "ingest_detail": o.detail}
        it = final.get(o.cv_id) if o.cv_id else None
        if it is None:
            result["columns"].append(col)
            continue
        expl = svc.explain(m.run_id, o.cv_id)
        col.update({
            **items[o.cv_id], "score_raw": it.scored.raw_score,
            "band_label": expl["band_label"], "cv_flags": cv_flags.get(o.cv_id, []),
            "missing": it.features.missing_reason, "criteria": expl["criteria"],
            "contributions": expl["contributions"],
            "explain": expl.get("text"),
            "meta": metas.get(o.cv_id),
            "experiences": exps.get(o.cv_id, []),
            "cv_skills": skills.get(o.cv_id, []),
        })
        result["columns"].append(col)
    return result
