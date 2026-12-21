"""Rerank matching v2 (plan M05-M06, thiet ke rerank chot): loi BERTScore tren ma tran token luu san, trang thai
tieu chi, rerank-12 / rerank-L8, LambdaMART.

- `bertscore_core`: doc token JD / CV, R / P / F1 theo khoi (tieu chi, span), title_match chuc danh, to sang.
- `responsibility`: chon bang chung j*, trang thai tieu chi trach nhiem theo nguong R.
- `facts` + `criteria_status`: du lieu co cau truc cua CV va trang thai tieu chi cung (muc 8, 9).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Status = Literal["met", "partial", "not_met", "unknown"]
STATUS_ORDER = {"met": 3, "partial": 2, "unknown": 1, "not_met": 0}   # OR: lay tot nhat theo thu tu nay


@dataclass
class Criterion:
    """Mot dong `jd_criterion` (dinh dang chot o plan M03)."""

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
    """Trang thai mot tieu chi cho mot CV (bang `rerank_criterion`)."""

    criterion_id: str
    status: Status
    value: dict[str, Any] = field(default_factory=dict)       # so lieu: R, fit, months, threshold, level...
    evidence: list[dict[str, Any]] = field(default_factory=list)   # [{span_id, quote?, highlight?, ...}]


def load_criteria(db_connection, jd_id: str, version: int) -> list[Criterion]:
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
    """-> (co bi chan khong, tieu chi can xac minh). Xem `gate_detail`."""
    block, verify = gate_detail(criteria, statuses, gate)
    return bool(block), verify


def gate_detail(criteria: list[Criterion], statuses: dict[str, CriterionStatus], gate=None
                ) -> tuple[list[str], list[str]]:
    """Cong dieu kien quyet dinh (muc 9) -> (tieu chi chan, tieu chi can xac minh).

    critical + not_met -> chan; critical + partial/unknown -> xac minh. Ngoai le: ky nang critical `unknown` voi ly do
    `not_found` (CV du thong tin ma khong thay ky nang) -> chan mem khi `gate.critical_not_found_blocks`.
    M15 (`gate`, cach B mem): tieu chi bat buoc thuoc `gate.hard_types` duoc coi nhu critical. Thoi luong thieu
    khong qua `gate.duration_tolerance_months` thang -> xac minh thay vi chan.
    """
    hard = set(gate.hard_types) if gate is not None else set()
    block, verify = [], []
    for c in criteria:
        st = statuses.get(c.criterion_id)
        if st is None or not (c.critical or (c.required and c.type in hard)):
            continue
        if (c.critical and c.type == "skill_group" and st.status == "unknown" and gate is not None
                and gate.critical_not_found_blocks and (st.value or {}).get("reason") == "not_found"):
            block.append(c.criterion_id)
        elif st.status == "not_met":
            v = st.value or {}
            short = (v.get("threshold") or 0) - (v.get("months") or 0)
            # critical do recruiter danh dau: chan ngay; yeu cau cung thuong: thieu it thoi luong -> xac minh
            minor = (not c.critical and gate is not None and "threshold" in v
                     and short <= gate.duration_tolerance_months and c.type != "education")
            # bang cap JD cho "hoac tuong duong" (equivalent_months co gia tri): chua du duong thay the -> xac minh,
            # khong chan (chot 2026-12-11)
            minor = minor or (not c.critical and gate is not None and c.type == "education"
                              and c.fields.get("equivalent_months") is not None)
            (verify if minor else block).append(c.criterion_id)
        elif st.status in ("partial", "unknown"):
            verify.append(c.criterion_id)
    return block, verify
