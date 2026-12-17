"""Train the paraphrase-aware calibration and compare it with the shipped v1."""
from __future__ import annotations

import argparse
import json
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold

from .features import FEATURE_COLUMNS
from .io_utils import DATA
from .rubric import evaluate_rubric
from .scoring import (RUBRIC_FEATURE_COLUMNS, combine_model_and_rubric, predict_score,
                      rubric_feature_row, score_with_calibration)
from .semantic import DEFAULT_MODEL
from .train_bilingual import (ADDITIONAL_VI, EN_BANK, LEGACY, MOHLER_SHA256, MOHLER_URL, SUPPLEMENT,
                              SHARED_FEATURES, file_hash, interview_features, model_offset,
                              mohler_features, save_json, split_by_question)

EXTRA = DATA / "interview_answers_stability.csv"
BASELINE = DATA / "calibration_bertscore_bilingual.json"
SOURCE = "assistant_authored_stability"
COLUMNS = [*FEATURE_COLUMNS, *RUBRIC_FEATURE_COLUMNS]
PAIR = ["paraphrase-short", "paraphrase-alternate"]
VARIANTS = [*PAIR, "partial", "misconception"]
VERSION = "module3-bertscore-mohler-bilingual-v2"


def pairs(frame: pd.DataFrame, value: str) -> pd.DataFrame:
    return frame.loc[frame["label_source"].eq(SOURCE)].pivot(
        index=["question_id", "language"], columns="variant", values=value
    )


def fit(frame: pd.DataFrame, prior: Ridge, alpha: float, agreement: float) -> dict:
    # Balance languages without discarding any training answers.
    weights = frame["language"].map(len(frame) / (2 * frame["language"].value_counts())).to_numpy()
    x = frame[COLUMNS].to_numpy()
    y = frame["target_score"].to_numpy() - model_offset(prior, frame)
    center = np.average(x, weights=weights, axis=0)
    scale = np.maximum(.05, np.sqrt(np.average((x - center) ** 2, weights=weights, axis=0)))
    y_center = np.average(y, weights=weights)
    design = (x - center) / scale
    targets = y - y_center
    if agreement:
        pair_ids = pairs(frame.assign(position=np.arange(len(frame))), "position")
        left, right = (pair_ids[variant].to_numpy(dtype=int) for variant in PAIR)
        # Equal target scores become constraints on the difference between predictions.
        design = np.concatenate([design, design[left] - design[right]])
        targets = np.concatenate([targets, targets[left] - targets[right]])
        weights = np.concatenate([weights, agreement * (weights[left] + weights[right]) / 2])

    ridge = Ridge(alpha=alpha, fit_intercept=False).fit(design, targets, sample_weight=weights)
    residual_weights = ridge.coef_ / scale
    coefficients = dict(zip(COLUMNS, map(float, residual_weights), strict=True))
    for column, weight in zip(SHARED_FEATURES, prior.coef_, strict=True):
        coefficients[column] += float(weight)
    return {
        "feature_columns": COLUMNS,
        "coefficients": coefficients,
        "intercept": float(y_center - center @ residual_weights + prior.intercept_),
    }


def metrics(frame: pd.DataFrame, field: str) -> dict:
    error = (frame[field] - frame["target_score"]).to_numpy()
    result = {"n": len(frame), "mae": float(np.mean(np.abs(error))),
              "rmse": float(np.sqrt(np.mean(error ** 2)))}
    grouped = pairs(frame, field)
    if not grouped.empty:
        full_min = grouped[PAIR].min(axis=1)
        ordering = (full_min > grouped["partial"]) & (grouped["partial"] > grouped["misconception"])
        result.update({
            "paraphrase_mae": float((10 - grouped[PAIR]).abs().to_numpy().mean()),
            "paraphrase_gap": float((grouped[PAIR[0]] - grouped[PAIR[1]]).abs().mean()),
            "ordered_groups": int(ordering.sum()),
            "groups": len(grouped),
        })
    return result


def select_parameters(frame: pd.DataFrame, prior: Ridge) -> tuple[dict, dict]:
    folds = list(GroupKFold(5).split(frame, groups=frame["question_id"]))
    validation = frame[["question_id", "language", "target_score", "label_source", "variant"]].copy()
    candidates = []
    for alpha, agreement in product((3.0, 12.0, 40.0), (0.0, 3.0)):
        predictions = np.empty(len(frame))
        for train_ids, validation_ids in folds:
            model = fit(frame.iloc[train_ids], prior, alpha, agreement)
            predictions[validation_ids] = [
                predict_score(row, model) for row in frame.iloc[validation_ids].to_dict("records")
            ]
        for weight, margin in product((.5, .75, 1.0), (2.0, 6.0, 10.0)):
            validation["score"] = [
                round(combine_model_and_rubric(prediction, rubric, model_weight=weight,
                                               coverage_margin=margin, reference_match=match), 2)
                for prediction, rubric, match in zip(predictions, frame["rubric"],
                                                     frame["reference_match"], strict=True)
            ]
            by_language = {lang: metrics(group, "score") for lang, group in validation.groupby("language")}
            losses = [stat["mae"] + .25 * stat["paraphrase_gap"]
                      + (1 - stat["ordered_groups"] / stat["groups"]) for stat in by_language.values()]
            settings = {"alpha": alpha, "agreement": agreement,
                        "model_weight": weight, "coverage_margin": margin}
            candidates.append((np.mean(losses), settings, by_language))
    _, settings, validation_metrics = min(candidates, key=lambda result: result[0])
    return settings, validation_metrics


def run(mohler_path: Path, output: Path, device: str) -> None:
    output.mkdir(parents=True, exist_ok=True)
    print("Fitting Mohler prior", flush=True)
    mohler = mohler_features(mohler_path, device)
    mohler_train, mohler_test = (mohler.iloc[indices] for indices in split_by_question(mohler, .25))
    prior = Ridge(alpha=1).fit(mohler_train[SHARED_FEATURES], mohler_train["target_score"])
    print("Computing interview features and criterion evidence", flush=True)
    interview, bank = interview_features(device, pd.read_csv(EXTRA))
    interview["rubric"] = [
        evaluate_rubric(row.answer, bank[row.localized_id]["criteria"], "bertscore", DEFAULT_MODEL, device)
        for row in interview.itertuples()
    ]
    for name, values in pd.DataFrame([
        rubric_feature_row(row.rubric, row.language) for row in interview.itertuples()
    ]).items():
        interview[name] = values
    legacy = interview.loc[interview["label_source"].eq("synthetic_rubric")]
    _, held_out = split_by_question(legacy, .25)
    mask = interview["question_id"].isin(legacy.iloc[held_out]["question_id"])
    train, test = interview.loc[~mask], interview.loc[mask].copy()
    if not pairs(interview, "id")[VARIANTS].notna().all().all():
        raise ValueError("Each new stability group needs exactly one sample for each variant")

    print("Selecting parameters on grouped training folds", flush=True)
    settings, validation = select_parameters(train, prior)
    candidate = fit(train, prior, settings["alpha"], settings["agreement"])
    blend = {key: settings[key] for key in ("model_weight", "coverage_margin")}
    candidate.update({
        "model_version": VERSION,
        "mode": "bertscore",
        "bert_model_type": DEFAULT_MODEL,
        "label_source": "mohler_human+synthetic_rubric+assistant_graded+assistant_authored",
        "score_blend": {"en": blend, "vi": blend},
        "training": {
            "mohler": {"url": MOHLER_URL, "sha256": MOHLER_SHA256,
                       "train": len(mohler_train), "test": len(mohler_test)},
            "interview_file_hashes": {path.name: file_hash(path) for path in
                                      (LEGACY, ADDITIONAL_VI, SUPPLEMENT, EXTRA, EN_BANK,
                                       DATA / "interview_bank_v2.json")},
            "interview_train": train["language"].value_counts().to_dict(),
            "train_questions": sorted(train["question_id"].unique()),
            "test_questions": sorted(test["question_id"].unique()),
            "grouped_cv_settings": settings,
        },
    })
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    models = {"v1": baseline, "v2": candidate}
    for name, model in models.items():
        test[name] = [round(score_with_calibration(row._asdict(), row.rubric, model, row.language,
                                                 reference_match=row.reference_match), 2)
                      for row in test.itertuples(index=False)]
    test = test[["id", "question_id", "language", "target_score", "label_source", "variant", *models]]
    test.to_csv(output / "predictions.csv", index=False)

    outcomes = {}
    for cohort, data in (("previous_test", test.loc[~test["label_source"].eq(SOURCE)]),
                         ("new_challenge", test.loc[test["label_source"].eq(SOURCE)])):
        outcomes[cohort] = {
            lang: {name: metrics(group, name) for name in models}
            for lang, group in data.groupby("language")
        }
    mohler_mae = float(np.abs(prior.predict(mohler_test[SHARED_FEATURES]).clip(0, 10)
                             - mohler_test["target_score"]).mean())
    report = {"training": candidate["training"], "baseline_sha256": file_hash(BASELINE),
              "grouped_validation": validation, "mohler_prior_test_mae": mohler_mae, **outcomes}
    save_json(output / "metrics.json", report)
    save_json(output / "calibration_bertscore_stability.json", candidate)
    print(json.dumps(outcomes, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mohler-parquet", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    run(args.mohler_parquet, args.output, args.device)
