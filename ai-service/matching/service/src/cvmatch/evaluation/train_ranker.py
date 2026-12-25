"""Train hai model LightGBM LambdaRank (F và L) và bảng hiệu chỉnh isotonic trên tập dev.

Đầu vào: file feature của các cặp có nhãn (từ export_features.py). Đầu ra: `lgbm-<F|L>-<phiên bản>.txt` và
`iso-<F|L>-<phiên bản>.json` trong `config/models/`.
"""

import csv
import json
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import lightgbm as lgb
import numpy as np
from scipy.optimize import isotonic_regression

from cvmatch.shared.settings import load_settings
from cvmatch.evaluation.export_features import METADATA, SPLITS
from cvmatch.evaluation.metrics import ndcg_at_k
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES, FEATURES, FEATURE_SCHEMA, MONOTONE

PARAMS = {
    "objective": "lambdarank", "metric": "ndcg", "eval_at": [10], "label_gain": [0, 1, 3, 7],
    "lambdarank_truncation_level": 20, "learning_rate": 0.03, "num_leaves": 15, "max_depth": 5,
    "min_child_samples": 20, "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1,
    "lambda_l2": 1.0, "monotone_constraints_method": "advanced", "seed": 42, "deterministic": True,
    "force_col_wise": True, "num_threads": 1, "use_missing": True, "zero_as_missing": False,
    "verbosity": -1,
}
MAX_ROUNDS = 2000
STOP_ROUNDS = 100


def read_features(path):
    """Doc bang features va giu null de LightGBM hoc chieu thieu."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            header, rows = reader.fieldnames, list(reader)
    elif path.suffix.lower() == ".parquet":
        from pyarrow import parquet

        table = parquet.read_table(path)
        header, rows = table.column_names, table.to_pylist()
    else:
        raise ValueError("--features phai co duoi .csv hoac .parquet")
    missing = set((*METADATA, *ALL_FEATURES)) - set(header or ())
    if missing:
        raise ValueError(f"Thieu cot: {sorted(missing)}")
    return rows


def partition(rows):
    """Bo nhan null va JD don grade o train, giu thu tu JD/CV co dinh."""
    parts = {split: [] for split in SPLITS}
    totals, seen, owners = Counter(), set(), {}
    for row in rows:
        split, jd, cv = row["split"], row["jd_id"], row["cv_id"]
        if (split not in parts or owners.setdefault(jd, split) != split or (jd, cv) in seen
                or not (jd and cv and row["label_source"])):
            raise ValueError(f"Cap hoac split khong hop le: {jd}/{cv}/{split}")
        seen.add((jd, cv))
        totals[split] += 1
        grade = row["grade"]
        if grade in (None, ""):
            continue
        if isinstance(grade, bool) or str(grade) not in ("0", "1", "2", "3"):
            raise ValueError(f"Grade khong hop le: {grade}")
        parts[split].append({**row, "grade": int(grade)})
    for selected in parts.values():
        selected.sort(key=lambda r: (r["jd_id"], r["cv_id"]))
    train = []
    for _, group in groupby(parts["train"], key=lambda r: r["jd_id"]):
        batch = list(group)
        if len({row["grade"] for row in batch}) >= 2:
            train.extend(batch)
    parts["train"] = train
    counts = {split: {"input_pairs": totals[split], "pairs": len(selected),
                      "jds": len({row["jd_id"] for row in selected}),
                      "grades": dict(Counter(row["grade"] for row in selected)),
                      "label_sources": dict(Counter(row["label_source"] for row in selected))}
              for split, selected in parts.items()}
    return parts, counts


def matrix(rows, features):
    return np.array([[np.nan if row[f] in (None, "") else float(row[f]) for f in features] for row in rows])


def dataset(rows, features, x, reference=None):
    groups = [sum(1 for _ in group) for _, group in groupby(rows, key=lambda r: r["jd_id"])]
    return lgb.Dataset(x, label=[r["grade"] for r in rows], group=groups, feature_name=list(features),
                       reference=reference)


def fit_isotonic(raw, grades):
    """Gop gia tri raw trung truoc khi tinh isotonic co trong so."""
    knots, inv, counts = np.unique(raw, return_inverse=True, return_counts=True)
    positive = np.bincount(inv, weights=np.asarray(grades) >= 2)
    return knots, isotonic_regression(positive / counts, weights=counts).x


def mean_ndcg(rows, raw):
    """Tinh nDCG giong LGBM, voi hoa diem theo cv_id va JD toan 0 dat 1."""
    grouped = defaultdict(list)
    for row, value in zip(rows, raw):
        grouped[row["jd_id"]].append((row["cv_id"], row["grade"], value))
    metrics = []
    for group in grouped.values():
        labels = {cv: grade for cv, grade, _ in group}
        ranked = [cv for cv, _, _ in sorted(group, key=lambda r: (-r[2], r[0]))]
        value = ndcg_at_k(ranked, labels, 10)
        metrics.append(1.0 if value is None else value)
    return float(np.mean(metrics))


def train_ranker(rows, model_dir, model_rev, *, rounds=None, params_f=None):
    """Huan luyen hai schema va luu model cung moc hieu chinh. `rounds`: so vong co dinh, khong dung som
    (M11: co cap tuong phan, dung som theo dev chi gom cap goc dung qua som - xem m11/ttrain/tune.md)."""
    parts, counts = partition(rows)
    train, dev = parts["train"], parts["dev"]
    if not train or not dev:
        raise ValueError("Can train co JD nhieu grade va dev co nhan")
    if not model_rev or Path(model_rev).name != model_rev or model_rev in (".", ".."):
        raise ValueError("model_rev khong hop le")
    grades = np.array([row["grade"] for row in dev])
    artifacts = {}
    results = {}
    for model, features in FEATURES.items():
        train_set = dataset(train, features, matrix(train, features))
        x_dev = matrix(dev, features)
        dev_set = dataset(dev, features, x_dev, train_set)
        stop = [] if rounds else [lgb.early_stopping(STOP_ROUNDS, first_metric_only=True, verbose=False)]
        # M13 D-4: regularization rieng cho Model F (chon tren dev)
        extra = (params_f or {}) if model == "F" else {}
        booster = lgb.train({**PARAMS, **extra, "monotone_constraints": MONOTONE[model]}, train_set,
                            num_boost_round=rounds or MAX_ROUNDS, valid_sets=[dev_set], valid_names=["dev"],
                            callbacks=stop)
        raw = booster.predict(x_dev, raw_score=True, num_threads=1)
        knots, levels = fit_isotonic(raw, grades)
        probability = np.interp(raw, knots, levels)
        display = np.rint(100 * probability)
        schema = FEATURE_SCHEMA[model]
        artifacts[f"lgbm-{model}-{model_rev}.txt"] = booster.model_to_string() + f"\n# feature_schema={schema}\n"
        iso = {"feature_schema": schema, "x": knots.tolist(), "y": levels.tolist()}
        artifacts[f"iso-{model}-{model_rev}.json"] = json.dumps(iso, separators=(",", ":")) + "\n"
        results[model] = {"ndcg_at_10": mean_ndcg(dev, raw),
                          "lightgbm_ndcg_at_10": (booster.best_score.get("dev") or {}).get("ndcg@10"),
                          "best_iteration": booster.best_iteration or booster.current_iteration(),
                          "gain": dict(zip(features, booster.feature_importance(importance_type="gain").tolist())),
                          "display_score_quantiles": np.quantile(display, [0, .1, .25, .5, .75, .9, 1]).tolist(),
                          "bands": {"low": int((display < 40).sum()),
                                    "mid": int(((40 <= display) & (display < 70)).sum()),
                                    "high": int((display >= 70).sum())},
                          "brier": float(np.mean((probability - (grades >= 2)) ** 2))}
    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    for name, content in artifacts.items():
        (model_dir / name).write_text(content, encoding="utf-8", newline="\n")
    return {"model_rev": model_rev, "lightgbm": lgb.__version__, "counts": counts, "models": results,
            "params": {**PARAMS, "max_rounds": rounds or MAX_ROUNDS, "early_stopping_rounds": None if rounds else STOP_ROUNDS,
                       "monotone_constraints": MONOTONE}}


def cmd_train_ranker(args):
    settings = load_settings(args.config_dir)
    ranker = settings.rerank.ranker
    out = args.out or settings.config_dir / ranker.model_dir
    summary = train_ranker(read_features(args.features), out, args.model_rev or ranker.model_rev,
                           rounds=getattr(args, "rounds", None),
                           params_f=json.loads(args.params_f) if getattr(args, "params_f", None) else None)
    if args.report:
        path = Path(args.report)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    for model, metrics in summary["models"].items():
        print(f"{model}: dev nDCG@10={metrics['ndcg_at_10']:.6f}, iteration={metrics['best_iteration']} -> {out}")
    return 0
