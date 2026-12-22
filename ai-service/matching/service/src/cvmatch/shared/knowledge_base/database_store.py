"""Nạp bản chụp knowledge base (thư mục do kb-builder/export_snapshot.py xuất) vào PostgreSQL, và đọc lại.

- `import_snapshot`: kiểm mã băm sha256 từng file theo manifest (phát hiện file bị sửa tay), nạp 5 bảng và
  bảng `kb_version` trong MỘT giao dịch. Phiên bản đã có -> từ chối (trừ bản `-dev` với `replace=True`).
- `load_snapshot_db`: đọc lại thành `KBSnapshot` (giống hệt khi đọc từ thư mục bằng `KBSnapshot.from_dir`).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import psycopg

from cvmatch.shared.knowledge_base.snapshot import SNAPSHOT_FILES, KBSnapshot

# bảng -> các cột (tên bảng trùng tên file JSONL)
_COLS = {
    "skill_ontology": ("skill_id", "name", "aliases", "type", "parents", "categories_sibling_ok", "status"),
    "role_title_map": ("kind", "alias", "role_group", "level_rank"),
    "role_distance": ("group_a", "group_b", "m", "method"),
    "major_group": ("major_alias", "group"),
    "ambiguous_aliases": ("alias", "candidates"),
}


# Trường thiếu trong JSONL -> giá trị mặc định (cột không được NULL)
_DEFAULTS = {"aliases": [], "parents": [], "categories_sibling_ok": [], "candidates": [], "status": "accepted"}


class SnapshotError(Exception):
    pass


def read_snapshot_dir(path: str | Path) -> tuple[dict, dict[str, list[dict]]]:
    """Đọc thư mục bản chụp -> (manifest, {tên file: các dòng}); kiểm mã băm từng file."""
    folder = Path(path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    rows: dict[str, list[dict]] = {}
    for name in SNAPSHOT_FILES:
        text = (folder / f"{name}.jsonl").read_text(encoding="utf-8")
        expected = (manifest.get("files") or {}).get(name, {}).get("sha256")
        if expected and hashlib.sha256(text.encode("utf-8")).hexdigest() != expected:
            raise SnapshotError(f"{name}.jsonl không khớp sha256 trong manifest (file bị sửa?)")
        rows[name] = [json.loads(line) for line in text.splitlines() if line.strip()]
    return manifest, rows


def import_snapshot(db_connection: psycopg.Connection, path: str | Path, *, replace: bool = False) -> str:
    manifest, rows = read_snapshot_dir(path)
    version = manifest["ontology_version"]
    KBSnapshot.from_rows(manifest, rows)  # kiểm tên gọi trùng (dùng đúng hàm chuẩn hoá của CV / JD) trước khi ghi
    with db_connection.transaction():
        exists = db_connection.execute("SELECT 1 FROM kb_version WHERE ontology_version = %s", (version,)).fetchone()
        if exists:
            if not (replace and version.endswith("-dev")):
                raise SnapshotError(f"{version} đã được nạp; chỉ bản -dev mới được --replace")
            db_connection.execute("DELETE FROM kb_version WHERE ontology_version = %s", (version,))  # xoá dây chuyền cả 5 bảng
        db_connection.execute(
            "INSERT INTO kb_version(ontology_version, created_at, include_candidate, manifest)"
            " VALUES (%s, %s, %s, %s)",
            (version, manifest.get("created_at"), bool(manifest.get("include_candidate")),
             json.dumps(manifest, ensure_ascii=False)))
        with db_connection.cursor() as cursor:
            for name, cols in _COLS.items():
                data = [(version, *(row.get(c, _DEFAULTS.get(c)) if row.get(c) is not None else _DEFAULTS.get(c)
                                    for c in cols)) for row in rows[name]]
                if not data:
                    continue
                quoted_cols = ", ".join(f'"{c}"' for c in cols)
                row_template = "(" + ", ".join(["%s"] * (len(cols) + 1)) + ")"
                for start in range(0, len(data), 1000):      # ghi 1.000 dòng mỗi lệnh
                    part = data[start:start + 1000]
                    cursor.execute(f"INSERT INTO {name}(ontology_version, {quoted_cols}) VALUES "
                                   + ", ".join([row_template] * len(part)), [x for row in part for x in row])
    return version


def list_versions(db_connection: psycopg.Connection) -> list[dict]:
    return db_connection.execute("SELECT ontology_version, created_at, imported_at, include_candidate FROM kb_version"
                        " ORDER BY imported_at DESC").fetchall()


def load_snapshot_db(db_connection: psycopg.Connection, version: str | None = None) -> KBSnapshot:
    """Đọc bản chụp `version` từ database; None -> bản nạp gần nhất."""
    if version is None:
        row = db_connection.execute("SELECT ontology_version FROM kb_version ORDER BY imported_at DESC LIMIT 1").fetchone()
        if row is None:
            raise SnapshotError("chưa nạp bản chụp KB nào (chạy: cvmatch kb import)")
        version = row["ontology_version"]
    manifest_row = db_connection.execute("SELECT manifest FROM kb_version WHERE ontology_version = %s",
                                         (version,)).fetchone()
    if manifest_row is None:
        raise SnapshotError(f"không có bản chụp {version}")
    rows = {}
    for name, cols in _COLS.items():
        quoted_cols = ", ".join(f'"{c}"' for c in cols)
        rows[name] = [dict(row) for row in db_connection.execute(
            f"SELECT {quoted_cols} FROM {name} WHERE ontology_version = %s", (version,)).fetchall()]
    return KBSnapshot.from_rows(manifest_row["manifest"], rows)
