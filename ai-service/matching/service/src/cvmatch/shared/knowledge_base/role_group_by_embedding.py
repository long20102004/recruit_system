"""M12 D-2 buoc 5 (tang hai): gan nhom nghe bang cosine bge-m3 voi tam nhom khi chuc danh va tu khoa deu truot.

Tam nhom = trung binh vector (da chuan L2) cua cac muc gan chac: kinh nghiem CV co alias chuc danh KB va JD co alias
chuc danh, chi lay split train. File `config/models/<retrieve.role.embed_fallback.centroids>` (npz: groups, centroids,
embed_model). Chi ap dung khi encoder trung `embed_model` cua file (encoder gia trong test -> tat).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

MAX_LINES = 8


def experience_text(title: str | None, lines: list[str]) -> str:
    return "\n".join(x for x in [title or "", *lines[:MAX_LINES]] if x and x.strip())


@dataclass(frozen=True)
class RoleCentroids:
    groups: tuple[str, ...]
    matrix: np.ndarray          # (n_groups, dim), chuan L2
    embed_model: str
    min_cos: float
    second_margin: float

    def scores(self, dense: np.ndarray) -> np.ndarray:
        v = np.asarray(dense, dtype=np.float32)
        v = v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
        return v @ self.matrix.T

    def top(self, row: np.ndarray, *, hybrid: bool = False) -> list[tuple[str, float]]:
        order = np.argsort(-row)
        best = float(row[order[0]])
        if best < self.min_cos:
            return []
        out = [(self.groups[order[0]], round(best, 3))]
        if hybrid and len(order) > 1:
            second = float(row[order[1]])
            if second >= self.min_cos and best - second <= self.second_margin:
                out.append((self.groups[order[1]], round(second, 3)))
        return out


def load_centroids(settings, encoder_key: str | None) -> RoleCentroids | None:
    fb = settings.retrieve.role.embed_fallback
    if not fb.centroids:
        return None
    return _load(str(settings.config_dir / "models" / fb.centroids), encoder_key, fb.min_cos, fb.second_margin)


@lru_cache(maxsize=4)
def _load(path: str, encoder_key: str | None, min_cos: float, margin: float) -> RoleCentroids | None:
    if not Path(path).exists():
        return None
    data = np.load(path, allow_pickle=False)
    model = str(data["embed_model"])
    if encoder_key != model:
        return None
    m = data["centroids"].astype(np.float32)
    m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)
    return RoleCentroids(tuple(str(g) for g in data["groups"]), m, model, min_cos, margin)


def save_centroids(path: Path, groups: list[str], centroids: np.ndarray, embed_model: str, **meta) -> None:
    np.savez(path, groups=np.array(groups), centroids=centroids.astype(np.float32),
             embed_model=np.array(embed_model), **{k: np.array(v) for k, v in meta.items()})
