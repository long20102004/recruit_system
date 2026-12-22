"""Tiện ích ghi database dùng chung cho luồng CV và luồng JD: thử lại khi lỗi tạm thời, ghi nhật ký nạp."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable
from typing import TypeVar

import numpy as np
import psycopg
from pgvector import HalfVector
from psycopg.types.json import Jsonb

from cvmatch.shared.database import insert_rows  # noqa: F401 - để các file khác import từ đây

log = logging.getLogger(__name__)
T = TypeVar("T")

# Lỗi tạm thời của database (mất kết nối, xung đột giao dịch) -> thử lại
TRANSIENT = (psycopg.OperationalError, psycopg.errors.SerializationFailure,
             psycopg.errors.DeadlockDetected)


def with_retry(fn: Callable[[], T], attempts: int = 3, base_delay: float = 0.2) -> T:
    """Gọi `fn()`; lỗi tạm thời thì chờ rồi thử lại, mỗi lần chờ gấp đôi (0,2 s, 0,4 s...), tối đa `attempts` lần."""
    for attempt in range(attempts):
        try:
            return fn()
        except TRANSIENT as error:
            if attempt == attempts - 1:
                raise
            log.warning("lỗi tạm thời (%s), thử lại lần %d", type(error).__name__, attempt + 2)
            time.sleep(base_delay * (2 ** attempt))
    raise AssertionError("unreachable")


def halfvec(vector: np.ndarray) -> HalfVector:
    """Vector -> kiểu `halfvec` của pgvector (số thực 16 bit, tốn nửa dung lượng)."""
    return HalfVector(np.asarray(vector, dtype=np.float32))


def jsonb(value) -> Jsonb:
    return Jsonb(value)


def log_ingest(cur: psycopg.Cursor, entity: str, entity_id: str | None, status: str, *,
               version: int | None = None, errors: list | None = None, flags: Iterable[str] = (),
               detail: dict | None = None, duration_ms: int | None = None) -> None:
    cur.execute(
        "INSERT INTO ingest_log(entity, entity_id, version, status, errors, flags, detail, duration_ms)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (entity, entity_id, version, status, jsonb(errors or []), list(flags), jsonb(detail or {}),
         duration_ms),
    )


def log_ingest_now(db_connection: psycopg.Connection, *args, **kwargs) -> None:
    """Ghi nhật ký trong giao dịch RIÊNG (CV / JD dừng sớm, hoặc lỗi sau khi giao dịch chính đã rollback)."""
    with db_connection.transaction():
        with db_connection.cursor() as cur:
            log_ingest(cur, *args, **kwargs)


def upsert_unknown_skills(cur: psycopg.Cursor, items: Iterable[tuple], source: str) -> None:
    """Ghi kỹ năng lạ (chưa có trong KB): đã có thì cộng số lần gặp, chưa có thì thêm dòng.

    `items`: (chữ, ví dụ) hoặc (chữ, ví dụ, số lần); các chữ phải khác nhau (nơi gọi đã gộp).
    Bảng này giúp người soạn KB biết cần bổ sung kỹ năng nào.
    """
    rows = [(item[0], item[2] if len(item) > 2 else 1, item[1], [source]) for item in items]
    if rows:
        insert_rows(cur, "unknown_skill", ("text", "count", "example", "sources"), rows,
                    suffix="ON CONFLICT (text) DO UPDATE SET count = unknown_skill.count + EXCLUDED.count,"
                           " last_seen = now(),"
                           " sources = ARRAY(SELECT DISTINCT unnest(unknown_skill.sources || EXCLUDED.sources))")
