"""Fit the bilingual Ridge calibration using Mohler and HireLens interview data."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold, GroupShuffleSplit

from .features import FEATURE_COLUMNS
from .io_utils import DATA, load_questions, questions_by_id
from .rubric import evaluate_rubric
from .scoring import combine_model_and_rubric, predict_score
from .semantic import DEFAULT_MODEL
from .train_calibration import compute_features, metrics_dict

MOHLER_SHA256 = "6b120a31aac6eb69e5922b954f8dfc27846177394b8d8e6a7590b5741b19cc7c"
MOHLER_URL = "https://huggingface.co/datasets/nkazi/MohlerASAG/resolve/main/data/raw-oe-00001.parquet"
SHARED_FEATURES = [name for name in FEATURE_COLUMNS if name != "coverage_score"]
SUPPLEMENT = DATA / "interview_answers_bilingual.csv"
EN_BANK = DATA / "interview_bank_en.json"
LEGACY = DATA / "interview_answers_v2.csv"
ADDITIONAL_VI = DATA / "interview_answers_graded.csv"
VERSION = "module3-bertscore-mohler-bilingual-v1"


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mohler_features(path: Path, device: str) -> pd.DataFrame:
    if file_hash(path) != MOHLER_SHA256:
        raise ValueError("Mohler parquet SHA-256 does not match the pinned dataset")
    frame = pd.read_parquet(path)
    # Keep repeated prompts together even when they occurred in multiple assignments.
    groups = frame["question"].map(lambda value: " ".join(value.casefold().split()))
    qmap = {
        uid: {"reference_answer": ref, "criteria": []}
        for uid, ref in zip(frame["id"], frame["instructor_answer"], strict=True)
    }
    answers = pd.DataFrame({
        "id": frame["id"],
        "question_id": frame["id"],
        "answer": frame["student_answer"].map(
            lambda value: html.unescape(re.sub(r"<br\s*/?>", " ", value, flags=re.I)).strip()
        ),
        "target_score": frame["score_avg"] * 2,
    })
    # Blank responses, if present, carry their original labels and zero overlap.
    result = compute_features(answers, qmap, "bertscore", DEFAULT_MODEL, device)
    result["question_id"] = groups
    return result


def split_by_question(frame: pd.DataFrame, fraction: float) -> tuple[np.ndarray, np.ndarray]:
    return next(GroupShuffleSplit(n_splits=1, test_size=fraction, random_state=42)
                .split(frame, groups=frame["question_id"]))


def interview_features(device: str, extra_answers: pd.DataFrame | None = None):
    vietnamese = questions_by_id(load_questions(DATA / "interview_bank_v2.json"))
    english = json.loads(EN_BANK.read_text(encoding="utf-8"))
    if set(english) != set(vietnamese):
        raise ValueError("The English rubric must cover every Vietnamese bank question")
    qmap = {f"{qid}/vi": q for qid, q in vietnamese.items()}
    qmap.update({f"{qid}/en": q for qid, q in english.items()})
    legacy = pd.read_csv(LEGACY).assign(language="vi")
    graded = pd.read_csv(ADDITIONAL_VI).assign(language="vi")
    supplement = pd.read_csv(SUPPLEMENT)
    frames = [legacy, graded, supplement]
    if extra_answers is not None:
        frames.append(extra_answers)
    frame = pd.concat(frames, ignore_index=True)
    if frame["id"].duplicated().any() or not frame["target_score"].between(0, 10).all():
        raise ValueError("Invalid interview answer IDs or scores")
    if set(frame["language"]) != {"vi", "en"} or frame["answer"].isna().any():
        raise ValueError("Interview answers must cover both supported languages")
    local_ids = frame["question_id"] + "/" + frame["language"]
    result = compute_features(frame.assign(question_id=local_ids), qmap, "bertscore",
                              DEFAULT_MODEL, device)
    for name in ("question_id", "language", "label_source", "variant"):
        result[name] = frame[name]
    result["localized_id"] = local_ids
    result["reference_match"] = [
        answer.strip() == qmap[local_id]["reference_answer"].strip()
        for answer, local_id in zip(frame["answer"], local_ids, strict=True)
    ]
    return result, qmap


def artifact(coefficients, intercept: float) -> dict:
    return {
        "mode": "bertscore",
        "model_version": VERSION,
        "bert_model_type": DEFAULT_MODEL,
        "feature_columns": FEATURE_COLUMNS,
        "coefficients": dict(zip(FEATURE_COLUMNS, map(float, coefficients), strict=True)),
        "intercept": float(intercept),
        "label_source": "mohler_human+synthetic_rubric+assistant_graded+assistant_authored",
    }


def model_offset(model: Ridge | None, frame: pd.DataFrame):
    return model.predict(frame[SHARED_FEATURES]) if model is not None else 0.0


def fit_interview(frame: pd.DataFrame, prior: Ridge | None = None) -> dict:
    residual = Ridge(alpha=1).fit(frame[FEATURE_COLUMNS], frame["target_score"] - model_offset(prior, frame))
    weights = dict(zip(FEATURE_COLUMNS, residual.coef_, strict=True))
    intercept = residual.intercept_
    if prior is not None:
        for column, weight in zip(SHARED_FEATURES, prior.coef_, strict=True):
            weights[column] += weight
        intercept += prior.intercept_
    return artifact(weights.values(), intercept)


def select_blend(train: pd.DataFrame, prior: Ridge | None = None) -> dict:
    """Select the rubric blend from out-of-fold predictions on training questions."""
    predictions = np.empty(len(train))
    for fit_indices, validation_indices in GroupKFold(5).split(train, groups=train["question_id"]):
        model = fit_interview(train.iloc[fit_indices], prior)
        predictions[validation_indices] = [
            predict_score(row, model) for row in train.iloc[validation_indices].to_dict("records")
        ]
    split = train.assign(model_prediction=predictions)
    blends = {}
    for language, group in split.groupby("language"):
        # The first pair preserves the existing blend when candidates tie.
        options = product((0.5, 0.25, 0.75), (0.0, 2.0, 4.0))

        def mae(params):
            weight, margin = params
            errors = [
                abs(combine_model_and_rubric(row.model_prediction, row.rubric,
                                            model_weight=weight, coverage_margin=margin,
                                            reference_match=row.reference_match) - row.target_score)
                for row in group.itertuples()
            ]
            return np.mean(errors)

        weight, margin = min(options, key=mae)
        blends[language] = {"model_weight": weight, "coverage_margin": margin}
    return blends


def save_json(path: Path, values: dict) -> None:
    path.write_text(json.dumps(values, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def run(path: Path, output: Path, device: str) -> None:
    output.mkdir(parents=True, exist_ok=True)
    print("Computing English Mohler features", flush=True)
    mohler = mohler_features(path, device)
    print("Computing bilingual interview features", flush=True)
    interview, rubric_by_id = interview_features(device)
    # Split on the original bank so each question and all its translations stay together.
    legacy_indices = np.flatnonzero(interview["label_source"].eq("synthetic_rubric"))
    _, legacy_test = split_by_question(interview.iloc[legacy_indices], .25)
    test_questions = sorted(set(interview.iloc[legacy_indices[legacy_test]]["question_id"]))
    test_mask = interview["question_id"].isin(test_questions)
    mohler_train, mohler_test = (mohler.iloc[indices] for indices in split_by_question(mohler, .25))
    transfer = Ridge(alpha=1).fit(mohler_train[SHARED_FEATURES], mohler_train["target_score"])
    print("Computing interview rubric evidence", flush=True)
    interview["rubric"] = [
        evaluate_rubric(row.answer, rubric_by_id[row.localized_id]["criteria"],
                        "bertscore", DEFAULT_MODEL, device)
        for row in interview.itertuples()
    ]
    train, test = interview.loc[~test_mask], interview.loc[test_mask]
    base_train = train.loc[train["label_source"].eq("synthetic_rubric")]
    original = fit_interview(base_train)
    interview_only = fit_interview(train) | {"score_blend": select_blend(train)}
    bundle = fit_interview(train, transfer) | {"score_blend": select_blend(train, transfer)}
    models = {
        "original": original,
        "interview_only": interview_only,
        "mohler_transfer": bundle,
    }
    english_test = test.loc[test["language"].eq("en")]
    original_english = compute_features(
        english_test.assign(question_id=english_test["question_id"] + "/vi"),
        rubric_by_id, "bertscore", DEFAULT_MODEL, device
    ).set_index("id").to_dict("index")
    print("Evaluating full scoring path on held-out interview questions", flush=True)
    rows = []
    for row in test.to_dict("records"):
        predictions = {
            name: round(combine_model_and_rubric(
                predict_score(row, model), row["rubric"],
                reference_match="score_blend" in model and row["reference_match"],
                **model.get("score_blend", {}).get(row["language"], {})
            ), 2)
            for name, model in models.items()
        }
        if row["language"] == "en":
            legacy_rubric = evaluate_rubric(row["answer"], rubric_by_id[row["question_id"] + "/vi"]["criteria"],
                                            "bertscore", DEFAULT_MODEL, device)
            predictions["original_runtime"] = round(combine_model_and_rubric(
                predict_score(original_english[row["id"]], original), legacy_rubric), 2)
        else:
            predictions["original_runtime"] = predictions["original"]
        rows.append({key: row[key] for key in ("id", "question_id", "language",
                    "label_source", "variant", "target_score")} | predictions)
    predictions = pd.DataFrame(rows)
    predictions.to_csv(output / "interview_test_predictions.csv", index=False)
    held_mohler = mohler_test[["id", "target_score"]].copy()
    held_mohler["mohler_model"] = transfer.predict(mohler_test[SHARED_FEATURES]).clip(0, 10)
    held_mohler["mean_baseline"] = mohler_train["target_score"].mean()
    held_mohler.to_csv(output / "mohler_test_predictions.csv", index=False)

    def evaluate(frame, names):
        values = {}
        for name in names:
            values[name] = metrics_dict(frame["target_score"].to_numpy(), frame[name].to_numpy())
            if frame[name].nunique() <= 1:
                values[name]["pearson"] = None
        return values

    evaluation = {
        "split": {"seed": 42, "group_by": "question", "test_fraction": .25,
                  "interview_train_questions": sorted(set(train["question_id"])),
                  "interview_test_questions": test_questions,
                  "mohler_train_questions": int(mohler_train["question_id"].nunique()),
                  "mohler_test_questions": int(mohler_test["question_id"].nunique())},
        "sources": {"mohler": {"url": MOHLER_URL, "sha256": MOHLER_SHA256,
                               "train": len(mohler_train), "test": len(mohler_test)},
                    "rubrics": {path.name: file_hash(path) for path in
                                (DATA / "interview_bank_v2.json", EN_BANK)},
                    "interview": {label: {"sha256": file_hash(source),
                                           "train": int(train["label_source"].eq(label).sum()),
                                           "test": int(test["label_source"].eq(label).sum())}
                                  for label, source in (("synthetic_rubric", LEGACY),
                                                        ("assistant_graded", ADDITIONAL_VI),
                                                        ("assistant_authored", SUPPLEMENT))}},
        "interview_train_by_language": train["language"].value_counts().to_dict(),
        "interview_test_by_language": test["language"].value_counts().to_dict(),
        "interview_test": {
            language: evaluate(group, (*models, "original_runtime"))
            for language, group in predictions.groupby("language")
        },
        "interview_test_authored": {
            language: evaluate(group, (*models, "original_runtime"))
            for language, group in predictions.loc[predictions["label_source"].eq("assistant_authored")]
            .groupby("language")
        },
        "mohler_test_shared_model": evaluate(held_mohler, ("mohler_model", "mean_baseline")),
        "blends_from_grouped_cross_validation": {
            name: model["score_blend"] for name, model in models.items() if "score_blend" in model
        },
    }
    bundle.update({"split_strategy": "held_out_question_id", "training": evaluation["sources"],
                   "shared_mohler_coefficients": dict(zip(SHARED_FEATURES, map(float, transfer.coef_),
                                                         strict=True)),
                   "shared_mohler_intercept": float(transfer.intercept_)})
    save_json(output / "calibration_bertscore.json", bundle)
    save_json(output / "metrics.json", evaluation)
    print(json.dumps(evaluation["interview_test"], indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mohler-parquet", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    run(args.mohler_parquet, args.output, args.device)
