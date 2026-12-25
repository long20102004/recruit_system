"""Bước 3.3a: trạng thái của từng tiêu chí TRÁCH NHIỆM, chỉ dựa trên BERTScore Recall của câu bằng chứng.

    s = R của câu CV tốt nhất (câu bằng chứng, chọn ở step2_bertscore)
    không đạt : s >= partial nhưng câu bằng chứng là câu phủ định ("chưa từng làm ...")
    đạt       : s >= met                (0,805)
    một phần  : partial <= s < met      (0,775 .. 0,805)
    không rõ  : s < partial, hoặc CV không có câu nào

Ngưỡng ở `rerank.responsibility.status_thresholds`, chọn trên tập dữ liệu có nhãn (khác hai ngưỡng tau_hi / tau_lo
dùng để chọn bằng chứng và tô màu).
Không dựa vào động từ đầu câu: mỗi người viết một kiểu, phân loại theo động từ sai nhiều.
"""

from __future__ import annotations

from dataclasses import dataclass

from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus
from cvmatch.stage3_score_and_rank.step2_bertscore import CvScores


@dataclass(frozen=True)
class SpanMeta:
    """Thông tin một câu CV cần cho trạng thái: chữ gốc (để trích dẫn) và có phủ định không."""
    span_id: str
    text_raw: str
    negated: bool


def load_span_meta(db_connection, cv_ids: list[str]) -> dict[str, dict[str, SpanMeta]]:
    """cv_id -> mã câu -> SpanMeta."""
    out: dict[str, dict[str, SpanMeta]] = {}
    for r in db_connection.execute("SELECT cv_id::text AS cv_id, span_id, text_raw, has_negation FROM cv_bullet"
                          " WHERE cv_id = ANY(%s::uuid[]) AND span_id IS NOT NULL", (list(cv_ids),)):
        out.setdefault(r["cv_id"], {})[r["span_id"]] = SpanMeta(r["span_id"], r["text_raw"], r["has_negation"])
    return out


def recall_status(s: float, negated: bool, th) -> str:
    """Trạng thái từ điểm Recall `s`. `th`: ngưỡng (partial, met)."""
    if s < th.partial:
        return "unknown"
    if negated:
        return "not_met"
    return "met" if s >= th.met else "partial"


def apply_named_skills(criteria: list[Criterion], statuses: dict[str, CriterionStatus], names) -> None:
    """Hạ một bậc các dòng yêu cầu xoay quanh ĐÚNG MỘT kỹ năng của tin mà CV không có kỹ năng đó.

    BERTScore so nghĩa cả câu nên "Sử dụng Figma để thiết kế wireframe" vẫn khớp một phần với "Viết tài liệu thiết kế chi
    tiết", trái với dòng kỹ năng ngay bên dưới ghi "chưa thấy Figma". Dòng nêu từ hai kỹ năng trở lên thì giữ nguyên.
    Chỉ đổi trạng thái (lời giải thích); feature dùng thẳng điểm R nên không đổi. `names`: mã kỹ năng -> tên.
    """
    found, missing = set(), set()
    for c in criteria:
        if c.type == "skill_group" and c.criterion_id in statuses:
            concepts = {o["concept_id"] for o in c.fields.get("options", []) if o.get("concept_id")}
            (missing if statuses[c.criterion_id].status in ("unknown", "not_met") else found).update(concepts)
    for c in criteria:
        status = statuses.get(c.criterion_id)
        named = set(c.object_concepts) & (found | missing)
        if c.type != "responsibility" or status is None or len(named) != 1 or not named <= missing - found:
            continue
        lowered = {"met": "partial", "partial": "unknown"}.get(status.status)
        if lowered:
            statuses[c.criterion_id] = CriterionStatus(
                c.criterion_id, lowered, {**status.value, "missing_skill": names(next(iter(named)))},
                status.evidence if lowered != "unknown" else [])


def responsibility_status(criteria: list[Criterion], scores: CvScores | None, spans: dict[str, SpanMeta], *,
                          settings) -> dict[str, CriterionStatus]:
    """Trạng thái mọi tiêu chí trách nhiệm của một CV. Tiêu chí không có vector token / CV không có câu -> không rõ."""
    thresholds = settings.rerank.responsibility.status_thresholds
    statuses: dict[str, CriterionStatus] = {}
    for criterion in criteria:
        if criterion.type != "responsibility":
            continue
        best = scores.best.get(criterion.criterion_id) if scores else None
        if not best:
            statuses[criterion.criterion_id] = CriterionStatus(criterion.criterion_id, "unknown", {"R": 0.0})
            continue
        span = spans.get(best["span_id"])
        status = recall_status(best["R"], bool(span and span.negated), thresholds)
        value = {"R": round(best["R"], 4), "P": round(best["P"], 4), "F1": round(best["F1"], 4)}
        evidence = {"span_id": best["span_id"], "quote": span.text_raw if span else None}
        if "align" in best:
            evidence["align"] = best["align"]
        # không rõ: câu tốt nhất chỉ để tham khảo, không đưa ra làm bằng chứng
        statuses[criterion.criterion_id] = CriterionStatus(criterion.criterion_id, status, value,
                                                           [evidence] if status != "unknown" else [])
    return statuses
