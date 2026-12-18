"""Core scoring: BERTScore/fast + coverage + Ridge — dùng chung CLI và API."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import numpy as np

from .calibration import calibration_path
from .features import FEATURE_COLUMNS, bertscore_prf, build_feature_row, lexical_prf
from .io_utils import questions_by_id
from .localization import answer_language, localize_question
from .rubric import evaluate_rubric


@lru_cache(maxsize=4)
def load_calibration(mode: str) -> dict[str, Any]:
    path = calibration_path(mode)
    if not path.exists():
        raise FileNotFoundError(
            f"Chưa có {path}. Chạy: python -m src.train_calibration --mode {mode}"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def clear_calibration_cache() -> None:
    load_calibration.cache_clear()


def predict_score(feat: dict[str, Any], calib: dict[str, Any]) -> float:
    coefs = calib["coefficients"]
    intercept = float(calib["intercept"])
    columns = calib.get("feature_columns", FEATURE_COLUMNS)
    raw = intercept + sum(float(coefs[c]) * float(feat[c]) for c in columns)
    return float(np.clip(raw, 0, 10))


def combine_model_and_rubric(
    model_score: float,
    rubric: dict[str, Any],
    *,
    model_weight: float = 0.5,
    coverage_margin: float = 0.0,
    reference_match: bool = False,
) -> float:
    """Blend a global score with criterion coverage and cap keyword stuffing."""
    coverage = float(rubric["coverage_score"])
    rubric_score = 10 * coverage
    score = min(model_weight * model_score + (1 - model_weight) * rubric_score,
                rubric_score + 2 + coverage_margin * coverage)
    if rubric.get("keyword_only"):
        score = min(score, 1.0)
    elif reference_match and coverage >= 1 - 1e-6:
        score = 10.0
    return float(np.clip(score, 0, 10))


def rubric_feature_row(rubric: dict, language: str) -> dict[str, float]:
    criteria = rubric["criterion_results"]
    return {
        "rubric_coverage": rubric["coverage_score"],
        "semantic_evidence": sum(r["weight"] * (r["semantic_f1"] or 0) for r in criteria),
        "contradiction_weight": sum(r["weight"] for r in criteria if r["status"] == "contradicted"),
        "english_answer": float(language == "en"),
    }


RUBRIC_FEATURE_COLUMNS = ("rubric_coverage", "semantic_evidence", "contradiction_weight", "english_answer")


def score_with_calibration(
    features: dict, rubric: dict, calib: dict, language: str, *, reference_match: bool
) -> float:
    if "rubric_coverage" in calib.get("feature_columns", ()):
        features = features | rubric_feature_row(rubric, language)
    calibrated = predict_score(features, calib)
    blend = calib.get("score_blend", {}).get(language, {})
    return combine_model_and_rubric(calibrated, rubric, **blend,
                                   reference_match=bool(blend) and reference_match)


def _apportion(units: int, weights: list[float]) -> list[int]:
    """Allocate whole hundredths, breaking equal remainders in rubric order."""
    if not units:
        return [0] * len(weights)
    total = sum(weights)
    shares = [units * weight / total for weight in weights]
    amounts = [int(share) for share in shares]
    order = sorted(range(len(weights)), key=lambda i: shares[i] - amounts[i], reverse=True)
    for i in order[:units - sum(amounts)]:
        amounts[i] += 1
    return amounts


def award_points(score: float, criteria: list[dict]) -> float:
    """Keep evidence credit for coverage, and report each share of the calibrated score."""
    maxima = _apportion(1000, [c["weight"] for c in criteria])
    caps = [maximum if c["credit"] > 0 else 0 for c, maximum in zip(criteria, maxima)]
    target = min(round(round(score, 2) * 100), sum(caps))
    earned = [cap * c["credit"] for cap, c in zip(caps, criteria)]
    if target <= sum(earned):
        points = _apportion(target, earned)
    else:
        # Allocate the shortfall from full marks across partially supported
        # criteria. Missing and contradicted criteria always stay at zero.
        deductions = _apportion(sum(caps) - target, [cap - value for cap, value in zip(caps, earned)])
        points = [cap - deduction for cap, deduction in zip(caps, deductions)]
    for criterion, amount, maximum in zip(criteria, points, maxima):
        criterion["points"] = amount / 100
        criterion["max_points"] = maximum / 100
    return sum(points) / 100


def build_comment(covered: list[str], missing: list[str], score: float, language: str = "vi") -> str:
    if language == "en":
        if missing:
            return "Clarify the following points. " + " ".join(missing)
        if score >= 8.5:
            return "The answer covers the required points."
        return "An example would help make the answer more concrete."
    if score >= 8.5 and not missing:
        return "Câu trả lời đầy đủ các ý theo tiêu chí."
    if missing and covered:
        return (
            "Đã nêu được một số ý chính. "
            f"Nên bổ sung: {', '.join(missing)}."
        )
    if missing and not covered:
        return (
            "Câu trả lời chưa khớp rõ tiêu chí. "
            f"Hãy nêu: {', '.join(missing)}."
        )
    return "Câu trả lời ổn, có thể làm rõ thêm bằng ví dụ thực tế."


def evaluate_question(
    *,
    answer: str,
    question: dict[str, Any],
    mode: str = "fast",
    model_type: str | None = None,
    device: str | None = None,
    include_debug: bool = False,
    language: str | None = None,
) -> dict[str, Any]:
    """Chấm 1 câu với object câu hỏi đầy đủ (reference + criteria)."""
    answer = (answer or "").strip()
    if not answer:
        raise ValueError("answer trống")
    if "reference_answer" not in question or "criteria" not in question:
        raise ValueError("question cần có reference_answer và criteria")

    if mode not in {"fast", "bertscore", "finetune"}: raise ValueError("Unsupported scoring mode")
    if mode == "finetune":
        return _evaluate_finetune(answer, question, include_debug=include_debug)
    language = language or answer_language(answer)
    question = localize_question(question, language)
    calib = load_calibration(mode)
    ref = question["reference_answer"]

    if mode == "fast":
        p, r, f1 = lexical_prf(answer, ref)
    else:
        mt = model_type or calib.get("bert_model_type") or "bert-base-multilingual-cased"
        P, R, F1 = bertscore_prf([answer], [ref], model_type=mt, device=device)
        p, r, f1 = float(P[0]), float(R[0]), float(F1[0])

    feat = build_feature_row(answer, question, p, r, f1)
    reference_match = answer == ref.strip()
    rubric = evaluate_rubric(answer, question["criteria"], mode,
        model_type or calib.get("bert_model_type") or "bert-base-multilingual-cased", device,
        language=language, reference_match=reference_match)
    score = score_with_calibration(feat, rubric, calib, language, reference_match=reference_match)
    score = award_points(score, rubric["criterion_results"])
    covered = rubric["covered_labels"]
    missing = rubric["missing_labels"]

    result: dict[str, Any] = {
        "question_id": question.get("id"),
        "predicted_score": score,
        "score_scale": "0-10",
        "covered_points": covered,
        "missing_points": missing,
        "comment": build_comment(covered, missing, score, language),
        "language": language,
        "model_version": str(calib.get("model_version", "unknown")) + "+evidence-v5",
        "mode": mode,
        "bertscore_precision": round(p,4) if mode == "bertscore" else None,
        "bertscore_recall": round(r,4) if mode == "bertscore" else None,
        "bertscore_f1": round(f1,4) if mode == "bertscore" else None,
        "coverage_score": round(rubric["coverage_score"],4),
        "criterion_results": rubric["criterion_results"],
        "label_source": calib.get("label_source", "unknown"),
    }

    if include_debug:
        result["debug"] = {
            "bert_P": feat["bert_P"],
            "bert_R": feat["bert_R"],
            "bert_F1": feat["bert_F1"],
            "coverage_score": round(rubric["coverage_score"],4),
            "keyword_coverage_score": feat["coverage_score"],
            "length_norm": feat["length_norm"],
            "covered_keys": [c["key"] for c in rubric["criterion_results"] if c["status"]=="covered"],
            "missing_keys": [c["key"] for c in rubric["criterion_results"] if c["status"]!="covered"],
        }
    return result


def _evaluate_finetune(answer: str, question: dict[str, Any], include_debug: bool) -> dict[str, Any]:
    """Fine-tuned regressor supplies the global score. Rubric still supplies evidence."""
    from .regressor import model_version, predict_regression

    model_score = predict_regression(
        str(question.get("question") or ""),
        answer,
        question.get("reference_answer"),
    )
    rubric = evaluate_rubric(answer, question["criteria"], "finetune", None, None,
                             reference_match=answer == question["reference_answer"].strip())
    score = combine_model_and_rubric(model_score, rubric)
    score = award_points(score, rubric["criterion_results"])
    result: dict[str, Any] = {
        "question_id": question.get("id"),
        "predicted_score": score,
        "score_scale": "0-10",
        "covered_points": rubric["covered_labels"],
        "missing_points": rubric["missing_labels"],
        "comment": build_comment(rubric["covered_labels"], rubric["missing_labels"], score),
        "model_version": model_version() + "+evidence-v5",
        "mode": "finetune",
        "bertscore_precision": None,
        "bertscore_recall": None,
        "bertscore_f1": None,
        "coverage_score": round(rubric["coverage_score"], 4),
        "criterion_results": rubric["criterion_results"],
        "label_source": "assistant_graded+synthetic_rubric",
    }
    if include_debug:
        result["debug"] = {
            "finetune_score": round(model_score, 4),
            "coverage_score": result["coverage_score"],
        }
    return result


def evaluate_by_id(
    question_id: str,
    answer: str,
    mode: str = "fast",
    **kwargs: Any,
) -> dict[str, Any]:
    qmap = questions_by_id()
    if question_id not in qmap:
        raise KeyError(f"Không có question_id={question_id}. Có: {list(qmap)}")
    return evaluate_question(
        answer=answer,
        question=qmap[question_id],
        mode=mode,
        **kwargs,
    )
