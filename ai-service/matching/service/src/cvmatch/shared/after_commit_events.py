"""Sự kiện phát ra SAU KHI dữ liệu đã ghi xong vào database.

Một số phần giữ dữ liệu trong bộ nhớ (vd bộ đệm BERTScore) cần biết khi có CV / JD mới hoặc bị xoá. Chỉ được báo
sau khi giao dịch đã commit, nếu không bộ nhớ có thể chứa dữ liệu mà database đã rollback.

Cách dùng:
    on("cv_deleted", ham_xu_ly)      # đăng ký
    emit("cv_deleted", CvDeleted(cv_id="..."))   # phát, mọi hàm đã đăng ký được gọi

Hàm xử lý bị lỗi thì chỉ ghi log, không làm hỏng việc nạp (vì dữ liệu đã commit rồi).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CvCommitted:
    cv_id: str
    replaced_cv_id: str | None       # CV cũ của cùng người bị bản mới thay thế (nếu có)


@dataclass(frozen=True)
class CvDeleted:
    cv_id: str
    bullet_texts_raw: tuple[str, ...] = field(default=())


@dataclass(frozen=True)
class JdCommitted:
    jd_id: str
    version: int


@dataclass(frozen=True)
class JdStatusChanged:
    jd_id: str
    version: int
    status: str                      # open / closed


# tên sự kiện -> danh sách hàm xử lý
_HANDLERS: dict[str, list[Callable]] = defaultdict(list)


def on(event: str, handler: Callable) -> None:
    _HANDLERS[event].append(handler)


def off(event: str, handler: Callable) -> None:
    if handler in _HANDLERS[event]:
        _HANDLERS[event].remove(handler)


def emit(event: str, payload) -> None:
    for handler in list(_HANDLERS[event]):
        try:
            handler(payload)
        except Exception:  # noqa: BLE001
            log.exception("hàm xử lý sự kiện %s bị lỗi", event)
