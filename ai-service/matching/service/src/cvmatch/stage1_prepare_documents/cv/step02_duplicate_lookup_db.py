"""Bước 2 (phần tra database): tìm CV trùng / bản cũ của cùng người trong bảng `cv` của PostgreSQL."""

from __future__ import annotations

import psycopg

from cvmatch.stage1_prepare_documents.cv.cv_record import CvRecord, InMemoryDedup


_KEYS = " AND ontology_version = %s AND pipeline_version = %s AND embed_model = %s"


class PgDedup:
    """`keys` = (phiên bản KB, phiên bản luồng xử lý, model vector) của lần nạp. Có keys -> chỉ tìm trong dữ liệu
    CÙNG bộ phiên bản (dữ liệu của phiên bản khác là bản song song, không tính là "đã có" với cấu hình này)."""

    def __init__(self, db_connection: psycopg.Connection, keys: tuple[str, str, str] | None = None):
        self.db_connection = db_connection
        self.keys = keys

    def _k(self) -> tuple[str, tuple]:
        """(điều kiện SQL lọc theo bộ phiên bản, tham số) hoặc ("", ()) nếu không lọc."""
        return (_KEYS, tuple(self.keys)) if self.keys else ("", ())

    def find_by_hash(self, content_hash: str) -> str | None:
        """Chỉ so với bản MỚI NHẤT của mỗi người.

        Vì sao: ứng viên sửa CV rồi sửa về đúng nội dung cũ -> bản cũ đã không còn "mới nhất" và không còn trong
        chỉ mục tìm kiếm; trả mã của nó thì backend không match được. Khi đó CV đi tiếp và thành phiên bản mới.
        """
        k, p = self._k()
        row = self.db_connection.execute(
            "SELECT cv_id FROM cv WHERE content_hash = %s AND status <> 'deleted' AND is_latest" + k + " LIMIT 1",
            (content_hash, *p)).fetchone()
        return str(row["cv_id"]) if row else None

    def latest_version(self, candidate_key: str) -> tuple[str, int] | None:
        k, p = self._k()
        row = self.db_connection.execute(
            "SELECT cv_id, version FROM cv WHERE candidate_key = %s" + k + " ORDER BY version DESC LIMIT 1",
            (candidate_key, *p)).fetchone()
        return (str(row["cv_id"]), int(row["version"])) if row else None


class BatchDedup:
    """Tra cả database lẫn các CV đã xử lý trong CÙNG lô (chưa ghi), để hai file giống nhau trong một lô cũng bị bắt
    trùng, và hai bản của cùng người trong một lô nhận số phiên bản tăng dần."""

    def __init__(self, base: PgDedup):
        self.base = base
        self.pending = InMemoryDedup()

    def find_by_hash(self, content_hash: str) -> str | None:
        return self.pending.find_by_hash(content_hash) or self.base.find_by_hash(content_hash)

    def latest_version(self, candidate_key: str) -> tuple[str, int] | None:
        return self.pending.latest_version(candidate_key) or self.base.latest_version(candidate_key)

    def add(self, record: CvRecord) -> None:
        self.pending.add(record)
