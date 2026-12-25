"""Tiêu chí JD, trạng thái của từng tiêu chí với một CV, và cổng yêu cầu bắt buộc. Dùng chung trong bước 3 và 4.

Trạng thái một tiêu chí với một CV:
    met      đạt
    partial  một phần (vd yêu cầu 3 năm, CV có 2 năm)
    not_met  không đạt (có dữ liệu chứng minh thiếu)
    unknown  không rõ (CV thiếu thông tin để kết luận)

Cổng yêu cầu bắt buộc (`gate_detail`) chạy SAU model xếp hạng: CV không đạt một yêu cầu bắt buộc bị "chặn mềm" (điểm
tối đa ở nhóm giữa, xếp sau mọi CV qua cổng), thay vì chỉ bị trừ điểm.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Status = Literal["met", "partial", "not_met", "unknown"]
# Thứ tự từ tốt tới kém; nhóm "A hoặc B" lấy trạng thái tốt nhất theo thứ tự này
STATUS_ORDER = {"met": 3, "partial": 2, "unknown": 1, "not_met": 0}


@dataclass
class Criterion:
    """Một tiêu chí JD (một dòng bảng `jd_criterion`, tạo ở bước 1)."""

    criterion_id: str
    type: str
    required: bool
    critical: bool = False
    group_no: int | None = None
    text_raw: str = ""
    object_concepts: list[str] = field(default_factory=list)
    fields: dict[str, Any] = field(default_factory=dict)


@dataclass
class CriterionStatus:
    """Trạng thái một tiêu chí với một CV (bảng `rerank_criterion`)."""

    criterion_id: str
    status: Status
    value: dict[str, Any] = field(default_factory=dict)       # số liệu: R, months, threshold, level...
    evidence: list[dict[str, Any]] = field(default_factory=list)   # câu CV làm bằng chứng: [{span_id, quote, ...}]


def load_criteria(db_connection, jd_id: str, version: int) -> list[Criterion]:
    """Đọc mọi tiêu chí của một phiên bản JD, theo mã tiêu chí."""
    rows = db_connection.execute(
        "SELECT criterion_id, type, required, critical, group_no, text_raw, object_concepts, fields"
        " FROM jd_criterion WHERE jd_id = %s AND version = %s ORDER BY criterion_id", (jd_id, version)).fetchall()
    return [_criterion(r) for r in rows]


def load_criteria_many(conn, versions: dict[str, int]) -> dict[str, list[Criterion]]:
    """`load_criteria` cho nhieu JD bang mot truy van: may AI va DB o hai noi, moi truy van ton mot luot mang."""
    out: dict[str, list[Criterion]] = {jd_id: [] for jd_id in versions}
    for r in conn.execute(
            "SELECT c.jd_id, c.criterion_id, c.type, c.required, c.critical, c.group_no, c.text_raw, c.object_concepts,"
            " c.fields FROM jd_criterion c JOIN unnest(%s::text[], %s::int[]) AS q(jd_id, version)"
            " ON c.jd_id = q.jd_id AND c.version = q.version ORDER BY c.jd_id, c.criterion_id",
            (list(versions), list(versions.values()))).fetchall():
        out[r["jd_id"]].append(_criterion(r))
    return out


def _criterion(r) -> Criterion:
    return Criterion(criterion_id=r["criterion_id"], type=r["type"], required=r["required"], critical=r["critical"],
                     group_no=r["group_no"], text_raw=r["text_raw"],
                     object_concepts=list(r["object_concepts"] or []), fields=dict(r["fields"] or {}))


def gated(criteria: list[Criterion], statuses: dict[str, CriterionStatus], gate=None) -> tuple[bool, list[str]]:
    """-> (có bị chặn không, các tiêu chí cần xác minh). Xem `gate_detail`."""
    block, verify = gate_detail(criteria, statuses, gate)
    return bool(block), verify


def blocked_texts(criteria: list[Criterion], statuses: dict[str, CriterionStatus], gate=None) -> list[str]:
    """Chữ của các yêu cầu bắt buộc khiến hồ sơ bị xếp sau."""
    ids = set(gate_detail(criteria, statuses, gate)[0])
    return [c.text_raw for c in criteria if c.criterion_id in ids]


def gate_detail(criteria: list[Criterion], statuses: dict[str, CriterionStatus], gate=None
                ) -> tuple[list[str], list[str]]:
    """Cổng yêu cầu bắt buộc -> (tiêu chí chặn, tiêu chí cần xác minh).

    Xét các tiêu chí recruiter đánh dấu critical, và các tiêu chí bắt buộc thuộc loại "cứng" (`gate.hard_types`: bằng
    cấp, chứng chỉ, ngoại ngữ, số năm...):
    - không đạt -> chặn. Ngoại lệ (chỉ xác minh): thiếu thời gian không quá `duration_tolerance_months` tháng
      (vd cần 36, có 30); bằng cấp mà JD cho "hoặc kinh nghiệm tương đương".
    - một phần / không rõ -> cần xác minh.
    - kỹ năng critical "không rõ" vì CV đủ thông tin mà không thấy kỹ năng ở đâu (`not_found`) -> chặn.
    Tiêu chí critical luôn chặn khi không đạt, không có ngoại lệ.
    """
    hard_types = set(gate.hard_types) if gate is not None else set()
    block, verify = [], []
    for criterion in criteria:
        status = statuses.get(criterion.criterion_id)
        if status is None or not (criterion.critical or (criterion.required and criterion.type in hard_types)):
            continue
        if (criterion.critical and criterion.type == "skill_group" and status.status == "unknown" and gate is not None
                and gate.critical_not_found_blocks and (status.value or {}).get("reason") == "not_found"):
            block.append(criterion.criterion_id)
        elif status.status == "not_met":
            value = status.value or {}
            shortfall = (value.get("threshold") or 0) - (value.get("months") or 0)
            minor = (not criterion.critical and gate is not None and {"threshold", "months"} <= value.keys()
                     and shortfall <= gate.duration_tolerance_months and criterion.type != "education")
            minor = minor or (not criterion.critical and gate is not None and criterion.type == "education"
                              and criterion.fields.get("equivalent_months") is not None)
            (verify if minor else block).append(criterion.criterion_id)
        elif status.status in ("partial", "unknown"):
            verify.append(criterion.criterion_id)
    return block, verify
