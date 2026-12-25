"""Tạo hai model nhỏ "dev-fixture" (F và L) cùng bảng hiệu chỉnh từ dữ liệu ngẫu nhiên, chỉ dùng cho test.

Chạy: python -m cvmatch.stage3_score_and_rank.make_test_models
Model thật được train bằng `evaluation/train_ranker.py` trên dữ liệu có nhãn.
"""

import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
from scipy.optimize import isotonic_regression

from cvmatch.shared.settings import load_settings
from cvmatch.stage3_score_and_rank.feature_list import FEATURES, FEATURE_SCHEMA, MONOTONE


def _sample(rng, features, groups):
    """Dữ liệu giả: mỗi nhóm 12 CV, nhãn 0-3; feature = chất lượng + nhiễu; 12% giá trị bị xoá để giả dữ liệu thiếu."""
    group_size = 12
    grades = np.tile(np.repeat(np.arange(4), 3), groups)
    quality = (grades + 0.5) / 4
    x = np.clip(quality[:, None] + rng.normal(0, 0.25, (len(grades), len(features))), 0, 1)
    recency = features.index("months_since_relevant" if "months_since_relevant" in features
                             else "months_since_relevant_kb")
    x[:, recency] = (1 - x[:, recency]) * 120
    x[rng.random(x.shape) < 0.12] = np.nan
    return x, grades, [group_size] * groups


def train_fixture(model_dir: Path) -> None:
    model_dir.mkdir(parents=True, exist_ok=True)
    for model, features in FEATURES.items():
        rng = np.random.default_rng(42)
        x, grade, groups = _sample(rng, features, 32)
        dev, dev_grade, _ = _sample(rng, features, 12)
        params = dict(objective="lambdarank", label_gain=[0, 1, 3, 7], lambdarank_truncation_level=20,
                      learning_rate=0.03, num_leaves=15, max_depth=5, min_child_samples=20,
                      feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0,
                      monotone_constraints_method="advanced", monotone_constraints=MONOTONE[model],
                      use_missing=True, zero_as_missing=False, seed=42, deterministic=True,
                      force_col_wise=True, num_threads=1, verbosity=-1)
        booster = lgb.train(params, lgb.Dataset(x, label=grade, group=groups, feature_name=list(features)),
                            num_boost_round=12)
        schema = FEATURE_SCHEMA[model]
        (model_dir / f"lgbm-{model}-dev-fixture.txt").write_text(
            booster.model_to_string() + f"\n# feature_schema={schema}\n", encoding="utf-8", newline="\n")
        raw = booster.predict(dev, raw_score=True, num_threads=1)
        knots, inverse, counts = np.unique(raw, return_inverse=True, return_counts=True)
        positive = np.bincount(inverse, weights=(dev_grade >= 2).astype(float))
        fitted = isotonic_regression(positive / counts, weights=counts).x
        iso = {"feature_schema": schema, "x": knots.tolist(), "y": fitted.tolist()}
        (model_dir / f"iso-{model}-dev-fixture.json").write_text(
            json.dumps(iso, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    settings = load_settings()
    train_fixture(settings.config_dir / settings.rerank.ranker.model_dir)
