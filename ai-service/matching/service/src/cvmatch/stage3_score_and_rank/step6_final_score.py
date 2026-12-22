"""Bước 3.6: điểm thô -> điểm 0-100, nhóm high / mid / low, cổng yêu cầu bắt buộc, và thứ tự cuối cùng.

1. Hiệu chỉnh isotonic: bảng mốc (điểm thô -> xác suất "phù hợp"), học từ dữ liệu có nhãn, đơn điệu tăng. Điểm hiển
   thị = round(100 x xác suất). Vd điểm thô 1,3 nằm giữa hai mốc (1,0 -> 0,60) và (2,0 -> 0,80) -> 0,66 -> 66 điểm.
2. Nhóm: >= 70 high, >= 40 mid, còn lại low.
3. Cổng yêu cầu bắt buộc (criteria.gate_detail): CV bị chặn giữ nguyên điểm, nhưng nhóm tối đa là mid và xếp sau CV
   qua cổng trong cùng nhóm.
4. Thứ tự: theo nhóm, trong nhóm CV qua cổng trước, rồi điểm thô giảm dần, rồi mã.
"""

from dataclasses import dataclass, field, replace
from typing import Literal

import numpy as np

from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus, gate_detail

Band = Literal["high", "mid", "low"]


@dataclass(frozen=True)
class Isotonic:
    """Bảng hiệu chỉnh: x = điểm thô (tăng dần), y = xác suất tương ứng (không giảm, trong [0, 1])."""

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
        """Nội suy tuyến tính giữa hai mốc gần nhất; ngoài khoảng thì lấy mốc đầu / cuối."""
        return float(np.interp(raw_score, self.x, self.y))


@dataclass(frozen=True)
class Scored:
    item_id: str
    raw_score: float                    # điểm thô của LightGBM (dùng để xếp)
    display_score: int                  # điểm 0-100 hiển thị
    band: Band
    gated: bool                         # bị cổng yêu cầu bắt buộc chặn
    flags: tuple[str, ...] = ()         # cờ cho HR: requirement_not_met, needs_verification...
    verify_criteria: tuple[str, ...] = ()
    rank: int = 0
    probability: float = field(default=0.0, kw_only=True)

    @property
    def cap_applied(self) -> bool:
        return self.gated


def final_score(item_id: str, raw_score: float, calibration: Isotonic, criteria: list[Criterion],
                statuses: dict[str, CriterionStatus], *, high: int = 70, mid: int = 40, gate=None) -> Scored:
    """Điểm cuối của một cặp (xem bước 1-3 ở đầu file)."""
    probability = calibration.predict(raw_score)
    display = round(100 * probability)
    block, verify = gate_detail(criteria, statuses, gate)
    blocked = bool(block)
    band = "low" if display < mid else "high" if display >= high else "mid"
    if blocked and gate is not None:   # chặn mềm: giữ điểm chuyên môn, hạ nhóm, xếp sau CV qua cổng
        band = "low" if gate.band_cap == "low" or band == "low" else "mid"
    return Scored(item_id, raw_score, display, band, blocked, gate_flags(criteria, statuses, block, verify),
                  tuple(verify), probability=probability)


def gate_flags(criteria: list[Criterion], statuses: dict[str, CriterionStatus], block, verify) -> tuple[str, ...]:
    """Cờ cho HR: `critical_*` cho tiêu chí recruiter đánh dấu critical; yêu cầu bắt buộc thường dùng
    `requirement_not_met` / `needs_verification`."""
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


def sort_results(rows: list[Scored]) -> list[Scored]:
    """Xếp theo nhóm, trong nhóm CV qua cổng trước CV bị chặn, rồi điểm thô giảm dần; gán thứ hạng 1, 2, 3...

    Không đẩy MỌI CV bị chặn xuống sau mọi CV qua cổng (kể cả nhóm low): làm vậy biến chặn mềm thành chặn cứng ở
    top-N. CV bị chặn đã bị hạ nhóm, như vậy là đủ.
    """
    ordered = sorted(rows, key=lambda r: (_BAND_RANK[r.band], r.gated, -r.raw_score, r.item_id))
    return [replace(row, rank=i) for i, row in enumerate(ordered, 1)]
