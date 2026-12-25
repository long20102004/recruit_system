"""Đếm số tháng kinh nghiệm trên "lưới tháng", không cộng trùng các việc làm song song.

Công thức:

    số tháng (theo một điều kiện) = tổng qua từng tháng t của: trọng số CAO NHẤT trong các kinh nghiệm diễn ra ở t

Ví dụ: Kafka dùng ở dự án A (01–06) và dự án B (04–09) cùng năm. Cộng thẳng là 6 + 6 = 12 tháng, nhưng tháng 04–06
bị đếm hai lần. Trên lưới tháng: mỗi tháng 01..09 có ít nhất một dự án -> 9 tháng.

Trọng số cho phép tính "một phần": vd việc làm đúng nghề trọng số 1,0, việc gần nghề 0,5.

- Cách đếm tháng giống `months.month_span`: tính cả hai đầu; việc đang làm kéo tới tháng tham chiếu nhưng tháng đó
  chưa trọn nên không tính.
- Kinh nghiệm thiếu ngày không vào lưới, được trả riêng trong `undated` để nơi gọi tự quyết định
  (bước tìm ứng viên: tính tạm vài tháng; bước chấm điểm: trạng thái "không rõ").
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Generic, TypeVar

from cvmatch.shared.months import index_to_ym, month_span, ym_to_index

T = TypeVar("T")


@dataclass(frozen=True)
class Period:
    """Khoảng thời gian của một mục kinh nghiệm."""

    start_ym: str | None
    end_ym: str | None
    is_current: bool = False

    def months(self, reference_month: str | None = None) -> range | None:
        """Các chỉ số tháng của khoảng; None = thiếu ngày. Việc đang làm thì kết thúc ở `reference_month`."""
        end = (reference_month or self.end_ym) if self.is_current else self.end_ym
        return month_span(self.start_ym, end, is_current=self.is_current)


@dataclass
class TimelineResult(Generic[T]):
    months: float                       # tổng trọng số theo tháng (đã bỏ phần chồng nhau)
    last_full_ym: str | None            # tháng gần nhất có trọng số 1,0 (None = chưa từng)
    undated: list[T]                    # kinh nghiệm có trọng số > 0 nhưng thiếu ngày
    dated_months: int                   # số tháng có trọng số > 0 (không nhân trọng số)
    month_weights: list[float] = field(default_factory=list)   # trọng số từng tháng, cao trước

    def best_months(self, count: int) -> float:
        """Tổng trọng số của `count` tháng cao nhất: 150 tháng ở việc chỉ gần nghề 0,3 không thành 45 tháng đúng nghề
        (count = 60 -> 18)."""
        return round(sum(self.month_weights[:count]), 4)


def weighted_months(items: Sequence[T], period: Callable[[T], Period], weight: Callable[[T], float], *,
                    reference_month: str, window_months: int | None = None) -> TimelineResult[T]:
    """Tính trên lưới tháng như mô tả ở đầu file.

    `period(item)` cho biết khoảng thời gian của mục, `weight(item)` cho biết trọng số (0 = bỏ qua).
    `window_months`: chỉ tính chừng ấy tháng gần nhất trước `reference_month`; None = không giới hạn.
    """
    reference_index = ym_to_index(reference_month)
    window_start = reference_index - window_months if window_months else None
    best_weight_by_month: dict[int, float] = {}
    undated: list[T] = []
    for item in items:
        item_weight = float(weight(item))
        if item_weight <= 0:
            continue
        span = period(item).months(reference_month)
        if span is None:
            undated.append(item)
            continue
        for month in span:
            # bỏ tháng tham chiếu (chưa trọn) và tháng nằm ngoài cửa sổ
            if month >= reference_index or (window_start is not None and month < window_start):
                continue
            if item_weight > best_weight_by_month.get(month, 0.0):
                best_weight_by_month[month] = item_weight
    full_months = [month for month, value in best_weight_by_month.items() if value >= 1.0]
    return TimelineResult(months=round(sum(best_weight_by_month.values()), 4),
                          last_full_ym=index_to_ym(max(full_months)) if full_months else None,
                          undated=undated, dated_months=len(best_weight_by_month),
                          month_weights=sorted(best_weight_by_month.values(), reverse=True))


def months_since(year_month: str | None, reference_month: str, *, never: int) -> int:
    """Số tháng từ `year_month` (tháng cuối có kinh nghiệm) tới `reference_month`.

    0 nếu đang làm hoặc vừa kết thúc tháng trước; trả `never` nếu chưa từng có (year_month = None).
    """
    if year_month is None:
        return never
    return max(0, ym_to_index(reference_month) - 1 - ym_to_index(year_month))


def union_months(periods: Iterable[Period], reference_month: str) -> tuple[int, bool]:
    """(Tổng số tháng đi làm, không trọng số; mọi mục đều đủ ngày hay không)."""
    period_list = list(periods)
    result = weighted_months(period_list, lambda p: p, lambda p: 1.0, reference_month=reference_month)
    return result.dated_months, not result.undated
