import argparse
from math import log2

import numpy as np
import pytest

from cvmatch.evaluation.commands import register
from cvmatch.evaluation.evaluate_ranking import (
    bootstrap, compare_pairs, delta, equal_sum, evidence_metrics,
    pair_credit, ranked_metrics, ratio, use_f1,
)
from cvmatch.stage3_score_and_rank.step2_bertscore import CvScores


def test_rerank_cli_defaults():
    parser = argparse.ArgumentParser()
    register(parser.add_subparsers(required=True))
    args = parser.parse_args(["eval", "rerank", "--data-dir", "data", "--edit-map", "edits",
                              "--train-features", "features.csv", "--cache-dir", "cache", "--out", "report.md"])
    assert args.func.__name__ == "cmd_rerank"
    assert args.url.endswith("/cvmatch_v2_train")
    assert args.bootstrap == 10_000


def test_rank_metrics_use_gains_and_production_rrf_order():
    rows = [{"jd_id": "j", "cv_id": cv, "grade": grade}
            for cv, grade in [("a", 0), ("b", 3), ("c", 2)]]
    scores = {("j", cv): 0.2 for cv in "abc"}
    order = {("j", cv): rank for rank, cv in enumerate("bca")}
    expected = (7 / log2(3) + 3 / log2(4)) / (7 + 3 / log2(3))
    assert ranked_metrics(rows, scores)["j"] == pytest.approx((expected, 1))
    assert ranked_metrics(rows, scores, rrf_order=order)["j"] == (1, 1)
    assert ranked_metrics(rows[:1], scores)["j"] == (None, None)


def test_recall_uses_grade_two_as_relevant():
    rows = [{"jd_id": "j", "cv_id": str(i), "grade": grade}
            for i, grade in enumerate([2, 1, 1, 0, 0, 3])]
    scores = {("j", str(i)): -i for i in range(6)}
    assert ranked_metrics(rows, scores)["j"][1] == 0.5


def test_pair_credit_and_cluster_bootstrap():
    assert [pair_credit(1, 0), pair_credit(0, 1), pair_credit(1, 1)] == [1, 0, 0.5]
    a, b = ({"jd_id": "j", "cv_id": cv} for cv in ("a", "b"))
    scores = {("j", "a"): 1, ("j", "b"): 0}
    assert compare_pairs([(a, b), (b, a)], scores) == {"j": (1, 2)}
    assert bootstrap({"j": (1, 2), "k": (1, 1)}, 500, ratio)[0] == pytest.approx(2 / 3)
    assert delta({"j": (1, 2)}, {"j": (0, 2)}, 10, ratio_inputs=True) == (0.5, 0.5, 0.5)


def test_evidence_scores_gold_spans_and_all_four_statuses():
    rows = [
        {"jd_id": "j", "status": "met", "predicted": "met", "span_ids": ["a", "b"], "j_star": "b"},
        {"jd_id": "j", "status": "partial", "predicted": "met", "span_ids": ["c"], "j_star": None},
        {"jd_id": "j", "status": "unknown", "predicted": "unknown", "span_ids": [], "j_star": "c"},
    ]
    p1, f1, matrix = evidence_metrics(rows, 10)
    assert p1 == (0.5, 0.5, 0.5)
    assert f1[0] == pytest.approx((2 / 3 + 1) / 4)
    assert matrix[1][0] == 1 and matrix[3][3] == 1


def test_equal_weight_directions_and_null():
    features = ("months_since_relevant", "responsibility_coverage", "title_match")
    assert equal_sum({"months_since_relevant": 60, "responsibility_coverage": .5, "title_match": None}, features, 120) == 1
    assert equal_sum({"months_since_relevant": 150, "responsibility_coverage": None, "title_match": ""}, features, 120) == 0


def test_f1_can_select_a_different_span_than_recall():
    scores = CvScores(["recall", "f1"], np.array([[.9, .8]]), np.array([[.1, .8]]), .75,
                      {"R01": {"span_id": "recall", "R": .9}})
    use_f1({"cv": scores}, ["R01"])
    assert scores.best["R01"]["span_id"] == "f1"
    assert scores.best["R01"]["R"] == pytest.approx(.8)
    assert scores.title_f1 == .75
