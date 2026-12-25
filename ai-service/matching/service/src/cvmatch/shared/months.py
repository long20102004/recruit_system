"""Tính toán với tháng dạng chuỗi "YYYY-MM" (vd "2024-03"), dùng cho kinh nghiệm làm việc.

Để cộng trừ tháng dễ dàng, mỗi tháng được đổi thành một số nguyên "chỉ số tháng":
    chỉ số = năm * 12 + (tháng - 1)        "2024-03" -> 2024*12 + 2 = 24290

Quy ước đếm tháng của một mục kinh nghiệm:
- tính cả tháng bắt đầu lẫn tháng kết thúc;
- mục đang làm: tháng kết thúc là tháng hiện tại, nhưng tháng hiện tại chưa trọn nên KHÔNG tính.

Ví dụ: 2022-03 .. đang làm (nạp CV tháng 2026-11) = 56 tháng;
       2019-01..2020-06 cộng 2020-03..2022-12 = 48 tháng (phần chồng nhau chỉ tính một lần).
"""

from __future__ import annotations

from collections.abc import Iterable


def ym_to_index(year_month: str) -> int:
    """"2024-03" -> 24290 (xem giải thích ở đầu file)."""
    year, month = year_month.split("-")
    return int(year) * 12 + int(month) - 1


def index_to_ym(month_index: int) -> str:
    """24290 -> "2024-03"."""
    return f"{month_index // 12:04d}-{month_index % 12 + 1:02d}"


def add_months(year_month: str, count: int) -> str:
    """add_months("2024-11", 3) -> "2025-02"."""
    return index_to_ym(ym_to_index(year_month) + count)


def month_span(start: str | None, end: str | None, *, is_current: bool = False) -> range | None:
    """Các chỉ số tháng mà một mục kinh nghiệm phủ. Thiếu ngày, hoặc kết thúc trước khi bắt đầu -> None."""
    if not start or not end:
        return None
    first, last = ym_to_index(start), ym_to_index(end)
    if is_current:
        last -= 1          # tháng hiện tại chưa trọn
    if is_current and last == first - 1:
        return range(first, first)      # vừa vào làm tháng này: đủ ngày, mới có 0 tháng trọn
    if last < first:
        return None
    return range(first, last + 1)


def count_months(spans: Iterable[range | None]) -> int:
    """Tổng số tháng của nhiều khoảng, phần chồng nhau chỉ tính một lần."""
    months: set[int] = set()
    for span in spans:
        if span is not None:
            months.update(span)
    return len(months)
