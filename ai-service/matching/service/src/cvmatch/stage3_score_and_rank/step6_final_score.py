"""Hieu chinh diem, gan band va xep cac ket qua qua cong."""

from dataclasses import dataclass, field, replace
from typing import Literal

import numpy as np

from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus, gate_detail

Band = Literal["high", "mid", "low"]


@dataclass(frozen=True)
class Isotonic:
    x: tuple[float, ...]
    y: tuple[float, ...]

    def __post_init__(self):
        if (not self.x or len(self.x) != len(self.y)
                or not all(np.isfinite(self.x)) or not all(np.isfinite(self.y))
                or any(a >= b for a, b in zip(self.x, self.x[1:]))
                or any(a > b for a, b in zip(self.y, self.y[1:]))
                or not 0 <= self.y[0] <= self.y[-1] <= 1):
            raise ValueError("moc hieu chinh isotonic khong hop le")

    def predict(self, raw_score: float) -> float:
        return float(np.interp(raw_score, self.x, self.y))


@dataclass(frozen=True)
class Scored:
    item_id: str
    raw_score: float
    display_score: int
    band: Band
    gated: bool
    flags: tuple[str, ...] = ()
    verify_criteria: tuple[str, ...] = ()
    rank: int = 0
    probability: float = field(default=0.0, kw_only=True)

    @property
    def cap_applied(self) -> bool:
        return self.gated


def score(item_id: str, raw_score: float, calibration: Isotonic, criteria: list[Criterion],
          statuses: dict[str, CriterionStatus], *, high: int = 70, mid: int = 40, gate=None) -> Scored:
    probability = calibration.predict(raw_score)
    display = round(100 * probability)
    block, verify = gate_detail(criteria, statuses, gate)
    blocked = bool(block)
    band = "low" if display < mid else "high" if display >= high else "mid"
    if blocked and gate is not None:   # M15 cong mem: giu diem chuyen mon, ha band, xep sau CV qua cong
        band = "low" if gate.band_cap == "low" or band == "low" else "mid"
    return Scored(item_id, raw_score, display, band, blocked, gate_flags(criteria, statuses, block, verify),
                  tuple(verify), probability=probability)


def gate_flags(criteria: list[Criterion], statuses: dict[str, CriterionStatus], block, verify) -> tuple[str, ...]:
    """Co tach theo nguon: `critical_*` chi cho tieu chi recruiter danh dau; yeu cau cung thuong (`gate.hard_types`)
    dung `requirement_not_met` / `needs_verification`."""
    critical = {c.criterion_id for c in criteria if c.critical}
    flags = []
    for cid in block:
        if cid not in critical:
            flags.append("requirement_not_met")
        elif statuses[cid].status == "unknown":
            flags.append("critical_not_found")
        else:
            flags.append("critical_not_met")
    flags += ["critical_needs_verification" if cid in critical else "needs_verification" for cid in verify]
    return tuple(dict.fromkeys(flags))


_BAND_RANK = {"high": 0, "mid": 1, "low": 2}


def order(rows: list[Scored]) -> list[Scored]:
    """Xep theo band, trong band CV qua cong truoc CV bi chan, roi diem tho (rr-4.0, F10).

    CV bi chan da bi ha band toi da `gate.band_cap`; truoc day moi CV bi chan dung sau MOI CV qua cong (ke ca band
    thap), bien cong mem thanh cong cung o top-N."""
    ordered = sorted(rows, key=lambda r: (_BAND_RANK[r.band], r.gated, -r.raw_score, r.item_id))
    return [replace(row, rank=i) for i, row in enumerate(ordered, 1)]
