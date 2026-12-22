"""Đoán nhóm nghề bằng độ giống vector, dùng khi chức danh và từ khoá đều không tra được.

Mỗi nhóm nghề (Backend, Frontend, Data...) có một "tâm" = trung bình vector bge-m3 của các mục đã biết chắc nhóm
(kinh nghiệm CV và JD có chức danh nằm trong KB). Muốn đoán một mục mới: tính vector của nó, so cosine với từng tâm,
nhóm gần nhất thắng nếu cosine >= `min_cos`.

Ví dụ: "Kỹ sư phần mềm - làm API thanh toán" không có chức danh trong KB, nhưng vector gần tâm Backend nhất
(0,71) -> gán Backend.

File tâm: `config/models/<retrieve.role.embed_fallback.centroids>` (npz gồm groups, centroids, embed_model).
Chỉ dùng khi encoder đang chạy đúng là model đã tạo file (encoder giả trong test -> tự tắt).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

MAX_LINES = 8          # chỉ lấy chức danh + 8 dòng mô tả đầu để tính vector


def experience_text(title: str | None, lines: list[str]) -> str:
    """Văn bản đại diện cho một mục kinh nghiệm: chức danh và vài dòng mô tả đầu."""
    return "\n".join(x for x in [title or "", *lines[:MAX_LINES]] if x and x.strip())


@dataclass(frozen=True)
class RoleCentroids:
    groups: tuple[str, ...]
    matrix: np.ndarray          # (số nhóm, số chiều), mỗi hàng là tâm một nhóm, độ dài 1
    embed_model: str
    min_cos: float
    second_margin: float

    def scores(self, dense: np.ndarray) -> np.ndarray:
        """Cosine của từng vector với từng tâm nhóm -> ma trận (số vector, số nhóm)."""
        vectors = np.asarray(dense, dtype=np.float32)
        vectors = vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-12)
        return vectors @ self.matrix.T

    def top(self, row: np.ndarray, *, hybrid: bool = False) -> list[tuple[str, float]]:
        """Nhóm gần nhất (nếu đủ gần). `hybrid=True` (JD lai): nhận thêm nhóm thứ hai nếu sát nhóm thứ nhất."""
        order = np.argsort(-row)
        best = float(row[order[0]])
        if best < self.min_cos:
            return []
        result = [(self.groups[order[0]], round(best, 3))]
        if hybrid and len(order) > 1:
            second = float(row[order[1]])
            if second >= self.min_cos and best - second <= self.second_margin:
                result.append((self.groups[order[1]], round(second, 3)))
        return result


def load_centroids(settings, encoder_key: str | None) -> RoleCentroids | None:
    fallback = settings.retrieve.role.embed_fallback
    if not fallback.centroids:
        return None
    return _load(str(settings.config_dir / "models" / fallback.centroids), encoder_key, fallback.min_cos,
                 fallback.second_margin)


@lru_cache(maxsize=4)
def _load(path: str, encoder_key: str | None, min_cos: float, margin: float) -> RoleCentroids | None:
    if not Path(path).exists():
        return None
    data = np.load(path, allow_pickle=False)
    model = str(data["embed_model"])
    if encoder_key != model:     # tâm tính bằng model khác -> không so được
        return None
    matrix = data["centroids"].astype(np.float32)
    matrix /= np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-12)
    return RoleCentroids(tuple(str(g) for g in data["groups"]), matrix, model, min_cos, margin)


def save_centroids(path: Path, groups: list[str], centroids: np.ndarray, embed_model: str, **meta) -> None:
    np.savez(path, groups=np.array(groups), centroids=centroids.astype(np.float32),
             embed_model=np.array(embed_model), **{k: np.array(v) for k, v in meta.items()})
