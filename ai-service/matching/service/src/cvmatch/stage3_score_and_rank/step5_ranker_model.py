"""Bước 3.5: model LightGBM biến 12 feature thành một điểm thô, kèm "đóng góp" của từng feature.

LightGBM (LambdaRank) là tập nhiều cây quyết định, được train để xếp CV phù hợp lên trên. Điểm thô chỉ có ý nghĩa để
so thứ tự; bước 6 đổi nó thành điểm 0-100.

Đóng góp (SHAP, `pred_contrib`): điểm thô = tổng đóng góp của từng feature + hằng số. Lấy 3 feature đẩy điểm lên
nhiều nhất và 3 feature kéo xuống nhiều nhất để giải thích ("điểm cao chủ yếu nhờ độ phủ trách nhiệm").

File model: `config/models/lgbm-<F|L>-<phiên bản>.txt` (dòng cuối ghi tên bộ feature để kiểm khớp) và
`iso-<F|L>-<phiên bản>.json` (bảng hiệu chỉnh của bước 6). Feature thiếu (None) đưa vào model dạng NaN; LightGBM đã học
cách xử lý giá trị thiếu lúc train.
"""

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np

from cvmatch.stage3_score_and_rank.step4_features import FeatureRow
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES, FEATURES, FEATURE_SCHEMA, Model
from cvmatch.stage3_score_and_rank.step6_final_score import Isotonic


@dataclass(frozen=True)
class Contributions:
    pos: tuple[str, ...]     # tối đa 3 feature đẩy điểm lên nhiều nhất
    neg: tuple[str, ...]     # tối đa 3 feature kéo điểm xuống nhiều nhất


@dataclass(frozen=True)
class Prediction:
    raw_score: float
    contrib_top: Contributions


@dataclass(frozen=True)
class Ranker:
    model: Model
    model_rev: str
    feature_schema: str
    features: tuple[str, ...]
    booster: lgb.Booster
    calibration: Isotonic

    @classmethod
    def load(cls, model_dir: Path, model: Model, model_rev: str) -> "Ranker":
        """Nạp model (lưu đệm; file đổi thì nạp lại nhờ đưa thời điểm sửa file vào khoá đệm)."""
        model_path = model_dir / f"lgbm-{model}-{model_rev}.txt"
        iso_path = model_dir / f"iso-{model}-{model_rev}.json"
        return _load(model_path, model_path.stat().st_mtime_ns, iso_path, iso_path.stat().st_mtime_ns,
                     model, model_rev)

    def predict(self, rows: list[FeatureRow]) -> list[Prediction]:
        """Điểm thô + đóng góp cho từng cặp."""
        if not rows:
            return []
        # ma trận (số cặp, số feature) theo đúng thứ tự cột của model; None -> NaN
        x = np.array([[row.values.get(f, np.nan) for f in self.features] for row in rows], dtype=np.float64)
        raw = self.booster.predict(x, raw_score=True, num_threads=1)
        contrib = self.booster.predict(x, pred_contrib=True, num_threads=1)[:, :-1]   # cột cuối là hằng số, bỏ
        return [Prediction(float(value), _top(self.features, weights)) for value, weights in zip(raw, contrib)]


def _top(features, weights) -> Contributions:
    pairs = tuple((f, w) for f, w in zip(features, weights) if f in ALL_FEATURES)
    pos = sorted(((f, w) for f, w in pairs if w > 0), key=lambda p: -p[1])
    neg = sorted(((f, w) for f, w in pairs if w < 0), key=lambda p: p[1])
    return Contributions(tuple(f for f, _ in pos[:3]), tuple(f for f, _ in neg[:3]))


@lru_cache(maxsize=8)
def _load(model_path, _model_mtime, iso_path, _iso_mtime, model, model_rev) -> Ranker:
    """Đọc và kiểm file model: tên bộ feature và thứ tự cột phải khớp `feature_list.py`, không thì báo lỗi ngay."""
    text = model_path.read_text(encoding="utf-8")
    body, sep, metadata = text.rstrip("\n").rpartition("\n")
    prefix = "# feature_schema="
    schema = metadata.removeprefix(prefix)
    if not sep or not metadata.startswith(prefix) or schema != FEATURE_SCHEMA[model]:
        raise ValueError(f"feature_schema khong hop le cho model {model}: {metadata!r}")
    features = FEATURES[model]
    iso = json.loads(iso_path.read_text(encoding="utf-8"))
    if iso.get("feature_schema") != schema:
        raise ValueError(f"feature_schema khong khop model {model}: can {schema}")
    booster = lgb.Booster(model_str=body + "\n")
    if tuple(booster.feature_name()) != features:
        raise ValueError(f"thu tu cot feature_schema khong khop model {model}")
    return Ranker(model, model_rev, schema, features, booster, Isotonic(tuple(iso["x"]), tuple(iso["y"])))
