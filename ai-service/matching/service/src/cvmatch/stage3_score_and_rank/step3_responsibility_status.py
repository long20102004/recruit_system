"""Trang thai tieu chi trach nhiem: chi dua tren BERTScore Recall cua cau bang chung (rr-4.0, plan F02).

    s_i = max_j R_ij, j* = argmax  -> span bang chung
    not_met : s_i >= partial va span j* phu dinh
    met     : s_i >= met
    partial : partial <= s_i < met
    unknown : s_i < partial, hoac CV khong co span
Nguong `rerank.responsibility.status_thresholds` chon tren E-dev (rieng voi tau_hi / tau_lo cua bang chung).

Khong dung dong tu / muc so huu: cach viet moi nguoi mot kieu, bo phan loai sai nhieu (ra soat 2026-12-14).
"""

from __future__ import annotations

from dataclasses import dataclass

from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus
from cvmatch.stage3_score_and_rank.step2_bertscore import CvScores


@dataclass(frozen=True)
class SpanMeta:
    span_id: str
    text_raw: str
    negated: bool


def load_span_meta(db_connection, cv_ids: list[str]) -> dict[str, dict[str, SpanMeta]]:
    out: dict[str, dict[str, SpanMeta]] = {}
    for r in db_connection.execute("SELECT cv_id::text AS cv_id, span_id, text_raw, has_negation FROM cv_bullet"
                          " WHERE cv_id = ANY(%s::uuid[]) AND span_id IS NOT NULL", (list(cv_ids),)):
        out.setdefault(r["cv_id"], {})[r["span_id"]] = SpanMeta(r["span_id"], r["text_raw"], r["has_negation"])
    return out


def recall_status(s: float, negated: bool, th) -> str:
    """`th`: StatusThresholds (partial, met)."""
    if s < th.partial:
        return "unknown"
    if negated:
        return "not_met"
    return "met" if s >= th.met else "partial"


def responsibility_status(criteria: list[Criterion], scores: CvScores | None, spans: dict[str, SpanMeta], *,
                          settings) -> dict[str, CriterionStatus]:
    """`cfg`: AppConfig (doc `rerank`). Tieu chi khong co ma tran token / CV khong co span -> unknown."""
    th = settings.rerank.responsibility.status_thresholds
    out: dict[str, CriterionStatus] = {}
    for c in criteria:
        if c.type != "responsibility":
            continue
        best = scores.best.get(c.criterion_id) if scores else None
        if not best:
            out[c.criterion_id] = CriterionStatus(c.criterion_id, "unknown", {"R": 0.0})
            continue
        sp = spans.get(best["span_id"])
        st = recall_status(best["R"], bool(sp and sp.negated), th)
        value = {"R": round(best["R"], 4), "P": round(best["P"], 4), "F1": round(best["F1"], 4)}
        ev = {"span_id": best["span_id"], "quote": sp.text_raw if sp else None}
        if "align" in best:
            ev["align"] = best["align"]
        # unknown: span tot nhat chi de tham khao, khong phai bang chung
        out[c.criterion_id] = CriterionStatus(c.criterion_id, st, value, [ev] if st != "unknown" else [])
    return out
