"""Khoá đọc / ghi cho `MatchingService`.

- Đọc (match, giải thích): nhiều luồng cùng lúc.
- Ghi (nạp / xoá CV, JD, đổi trạng thái, xem trước CV): độc quyền, một lúc chỉ một luồng, không luồng đọc nào.
- Ưu tiên ghi: khi có luồng đang chờ ghi, luồng đọc MỚI phải đợi (để việc nạp CV không bị đợi mãi khi match liên tục).
- Luồng đang giữ khoá ghi được xin thêm khoá (đọc hoặc ghi) mà không tự chặn mình (vd `preview_cv` giữ ghi rồi gọi
  match, giải thích). Luồng đang giữ khoá đọc thì KHÔNG được xin ghi (sẽ chờ nhau mãi); code không làm vậy.

Cài bằng `threading.Condition`: mỗi lần trạng thái đổi thì `notify_all` đánh thức các luồng đang chờ để chúng tự kiểm
tra lại điều kiện.
"""

from __future__ import annotations

import threading
from contextlib import contextmanager


class RWLock:
    def __init__(self) -> None:
        self._cond = threading.Condition(threading.Lock())
        self._readers: dict[int, int] = {}       # mã luồng -> số lần đang giữ khoá đọc
        self._writer: int | None = None          # mã luồng đang giữ khoá ghi
        self._write_depth = 0                    # số lần luồng ghi đã xin khoá (xin lồng nhau)
        self._waiting_writers = 0                # số luồng đang chờ ghi

    @contextmanager
    def read(self):
        me = threading.get_ident()
        with self._cond:
            if self._writer != me:
                # chờ khi có người đang ghi, hoặc có người chờ ghi (trừ khi mình đã đang đọc, để không tự chặn)
                while self._writer is not None or (self._waiting_writers and me not in self._readers):
                    self._cond.wait()
            self._readers[me] = self._readers.get(me, 0) + 1
        try:
            yield
        finally:
            with self._cond:
                n = self._readers[me] - 1
                if n:
                    self._readers[me] = n
                else:
                    del self._readers[me]
                self._cond.notify_all()

    @contextmanager
    def write(self):
        me = threading.get_ident()
        with self._cond:
            if self._writer == me:
                self._write_depth += 1
            else:
                if me in self._readers:
                    raise RuntimeError("dang giu khoa doc thi khong xin khoa ghi duoc")
                self._waiting_writers += 1
                try:
                    # chờ tới khi không ai ghi và không ai đọc
                    while self._writer is not None or self._readers:
                        self._cond.wait()
                finally:
                    self._waiting_writers -= 1
                self._writer, self._write_depth = me, 1
        try:
            yield
        finally:
            with self._cond:
                self._write_depth -= 1
                if not self._write_depth:
                    self._writer = None
                self._cond.notify_all()
