"""Kết nối PostgreSQL (kèm pgvector để lưu vector) và chạy migration.

Mọi dữ liệu của module matching nằm trong một database PostgreSQL duy nhất. Mỗi lần ghi một CV / JD gói trong
`transaction()`: hoặc ghi đủ mọi bảng, hoặc không ghi gì (lỗi giữa chừng thì rollback).
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DEFAULT_DB_URL = "postgresql://cvmatch:cvmatch@127.0.0.1:5433/cvmatch"
# ai-service/matching/service/migrations: các file 001_*.sql, 002_*.sql... chạy theo thứ tự số
MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "migrations"


def db_url() -> str:
    """Địa chỉ database: biến môi trường CVMATCH_DB_URL, không có thì dùng database local mặc định."""
    return os.environ.get("CVMATCH_DB_URL", DEFAULT_DB_URL)


def _register_vector(db_connection: psycopg.Connection) -> None:
    """Cho psycopg hiểu kiểu `vector` / `halfvec` của pgvector (chỉ khi extension đã được cài)."""
    with db_connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
        has_extension = cursor.fetchone() is not None
    if has_extension:
        from pgvector.psycopg import register_vector

        register_vector(db_connection)


def connect(url: str | None = None, *, autocommit: bool = True) -> psycopg.Connection:
    """Mở kết nối; mỗi dòng kết quả trả về dạng dict {tên cột: giá trị}.

    Vì sao mặc định autocommit=True: khi đó mỗi khối `with db_connection.transaction():` là một giao dịch thật và
    commit ngay khi ra khỏi khối. Nếu tắt autocommit, một câu SELECT trước đó đã ngầm mở giao dịch, `transaction()`
    chỉ còn là SAVEPOINT: dữ liệu chưa thật sự commit mà sự kiện "sau commit" đã phát đi.
    """
    db_connection = psycopg.connect(url or db_url(), autocommit=autocommit, row_factory=dict_row)
    _register_vector(db_connection)
    return db_connection


def open_pool(url: str | None = None, *, max_size: int | None = None) -> ConnectionPool:
    """Pool ket noi cho service chay lau: `with pool.connection() as conn` thay cho `connect()`.

    Mo ket noi toi DB o xa rat dat (TLS, dang nhap, dang ky kieu vector: ~2,7 s khi RTT 150 ms), nen giu lai
    dung tiep. `check` ton 1 luot di ve moi lan muon, doi lai khong giao ket noi da chet cho request.
    Het cho hoac DB hong: `PoolTimeout` (lop con cua `psycopg.OperationalError`) sau `timeout` giay.
    """
    max_size = max_size or int(os.environ.get("CVMATCH_DB_POOL", "10"))
    return ConnectionPool(url or db_url(), min_size=min(2, max_size), max_size=max_size, timeout=10,
                          kwargs={"autocommit": True, "row_factory": dict_row, "keepalives_idle": 30},
                          configure=_register_vector, check=ConnectionPool.check_connection,
                          name="cvmatch", open=True)


@contextmanager
def transaction(db_connection: psycopg.Connection) -> Iterator[psycopg.Cursor]:
    """Một giao dịch: lỗi bất kỳ bên trong khối -> rollback toàn bộ."""
    with db_connection.transaction():
        with db_connection.cursor() as cursor:
            yield cursor


def executemany(cursor: psycopg.Cursor, sql: str, rows: Sequence[Sequence[Any] | dict]) -> None:
    if rows:
        cursor.executemany(sql, rows)


# --------------------------------------------------------------------------- migration (tạo / sửa bảng)


def _migration_files(directory: Path = MIGRATIONS_DIR) -> list[Path]:
    return sorted(path for path in directory.glob("*.sql") if path.name[:3].isdigit())


def applied_migrations(db_connection: psycopg.Connection) -> set[str]:
    """Tên các file migration đã chạy (ghi trong bảng schema_migrations)."""
    with db_connection.cursor() as cursor:
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        cursor.execute("SELECT name FROM schema_migrations")
        return {row["name"] for row in cursor.fetchall()}


def migrate(url: str | None = None, directory: Path = MIGRATIONS_DIR) -> list[str]:
    """Chạy các file migrations/NNN_*.sql chưa chạy, theo thứ tự; mỗi file một giao dịch.

    Trả về danh sách file vừa chạy. Chạy lại lần hai không làm gì.
    """
    newly_applied: list[str] = []
    with psycopg.connect(url or db_url(), autocommit=True, row_factory=dict_row) as db_connection:
        already_applied = applied_migrations(db_connection)
        for path in _migration_files(directory):
            if path.name in already_applied:
                continue
            sql = path.read_text(encoding="utf-8")
            with db_connection.transaction():
                with db_connection.cursor() as cursor:
                    cursor.execute(sql)
                    cursor.execute("INSERT INTO schema_migrations(name) VALUES (%s)", (path.name,))
            newly_applied.append(path.name)
    return newly_applied


def list_tables(db_connection: psycopg.Connection, schema: str = "public") -> list[str]:
    with db_connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_name FROM information_schema.tables"
            " WHERE table_schema = %s AND table_type = 'BASE TABLE' ORDER BY table_name",
            (schema,),
        )
        return [row["table_name"] for row in cursor.fetchall()]


# --------------------------------------------------------------------------- ghi nhiều dòng một lúc


def insert_rows(cursor: psycopg.Cursor, table: str, cols: tuple[str, ...] | list[str], rows: list[tuple],
                *, chunk: int = 500, suffix: str = "", placeholders: str | None = None) -> None:
    """Chèn nhiều dòng bằng MỘT lệnh `INSERT ... VALUES (...), (...), ...` cho mỗi `chunk` dòng.

    Vì sao không dùng `cursor.executemany`: ở psycopg 3 nó gửi từng lệnh một, trên Windows / Docker Desktop mỗi
    lệnh trễ khoảng 40 ms (đo được 187 ms mỗi CV, so với vài ms khi gộp thành một lệnh).

    `placeholders`: mẫu cho một dòng khi khác mặc định, vd "(%s, to_tsvector('simple', %s))".
    `suffix`: phần thêm vào cuối lệnh, vd "ON CONFLICT DO NOTHING".
    """
    if not rows:
        return
    row_template = placeholders or "(" + ", ".join(["%s"] * len(cols)) + ")"
    head = f"INSERT INTO {table}({', '.join(cols)}) VALUES "
    for start in range(0, len(rows), chunk):
        part = rows[start:start + chunk]
        cursor.execute(head + ", ".join([row_template] * len(part)) + (f" {suffix}" if suffix else ""),
                       [value for row in part for value in row])
