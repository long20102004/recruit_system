"""Luoi thang dung chung cho moi thoi luong cua matching v2 (thiet ke retrieval muc 6.1, rerank muc 8).

    months(dieu kien) = sum_{thang t} max_{kinh nghiem e dang dien ra tai t} w(e, dieu kien)

- Moi thang lay trong so CAO NHAT trong cac kinh nghiem dang dien ra -> du an song song khong bi cong trung
  (Kafka o hai du an 01-06 va 04-09 cung nam = 9 thang, khong phai 12).
- Quy uoc dem thang giong `core/timeutil.month_span`: tinh ca hai dau; kinh nghiem dang lam (`is_current`) keo toi
  thang tham chieu nhung thang do chua tron nen khong tinh.
- Kinh nghiem thieu ngay (khong co start, hoac khong co end ma khong dang lam) khong vao luoi: tra ve rieng
  trong `undated` de ben goi quyet dinh (retrieval: dong gop `undated_months` thang + co; rerank: trang thai unknown).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from cvmatch.shared.months import index_to_ym, month_span, ym_to_index

T = TypeVar("T")


@dataclass(frozen=True)
class Period:
    start_ym: str | None
    end_ym: str | None
    is_current: bool = False

    def months(self, reference_month: str | None = None) -> range | None:
        """Tap chi so thang; None = thieu ngay. `ref_ym` thay `end_ym` cho kinh nghiem dang lam."""
        end = (reference_month or self.end_ym) if self.is_current else self.end_ym
        return month_span(self.start_ym, end, is_current=self.is_current)


@dataclass
class TimelineResult(Generic[T]):
    months: float                       # tong trong so theo thang (da khu chong lan)
    last_full_ym: str | None            # thang gan nhat co trong so 1,0 (None = chua tung)
    undated: list[T]                    # kinh nghiem co trong so > 0 nhung thieu ngay
    dated_months: int                   # so thang co trong so > 0 (khong nhan trong so)


def weighted_months(items: Sequence[T], period: Callable[[T], Period], weight: Callable[[T], float], *,
                    reference_month: str, window_months: int | None = None) -> TimelineResult[T]:
    """Tinh tren luoi thang. `window_months`: chi tinh `window_months` thang gan nhat truoc `ref_ym`
    (thang tham chieu khong tinh vi chua tron); None = khong gioi han."""
    ref = ym_to_index(reference_month)
    lo = ref - window_months if window_months else None
    best: dict[int, float] = {}
    undated: list[T] = []
    for it in items:
        w = float(weight(it))
        if w <= 0:
            continue
        span = period(it).months(reference_month)
        if span is None:
            undated.append(it)
            continue
        for t in span:
            if t >= ref or (lo is not None and t < lo):
                continue
            if w > best.get(t, 0.0):
                best[t] = w
    full = [t for t, w in best.items() if w >= 1.0]
    return TimelineResult(months=round(sum(best.values()), 4), last_full_ym=index_to_ym(max(full)) if full else None,
                          undated=undated, dated_months=len(best))


def months_since(ym: str | None, reference_month: str, *, never: int) -> int:
    """So thang tu `ym` (thang cuoi co kinh nghiem) den `ref_ym`; 0 neu dang lam / cung thang; `never` neu None."""
    if ym is None:
        return never
    return max(0, ym_to_index(reference_month) - 1 - ym_to_index(ym))


def union_months(periods: Iterable[Period], reference_month: str) -> tuple[int, bool]:
    """So thang hop (khong trong so) + co moi muc deu du ngay. Dung cho tong kinh nghiem di lam."""
    ps = list(periods)
    res = weighted_months(ps, lambda p: p, lambda p: 1.0, reference_month=reference_month)
    return res.dated_months, not res.undated
