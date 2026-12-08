"""Tests for the aggregate-only v7 chart export."""

from eval.chart_data_v7 import cv_f1, matching_values


def test_matching_values_handles_null_tolerance_and_invalid_numbers():
    expected = {"f1": 0.5, "missing": None}
    assert matching_values({"f1": 0.5 + 1e-10, "missing": None}, expected)
    assert not matching_values({"f1": 0.5 + 1e-8, "missing": None}, expected)
    assert not matching_values({"f1": float("nan"), "missing": None}, expected)
    assert not matching_values({"f1": 0.5, "missing": 0}, expected)
    assert not matching_values({"f1": 0.5}, expected)


def test_cv_f1_ignores_empty_and_aggregates_list_fields():
    from eval.chart_data import LIST_FIELDS

    score = {field: {"tp": 0, "fp": 0, "fn": 0} for field in LIST_FIELDS}
    assert cv_f1(score) is None
    score["skills"] = {"tp": 1, "fp": 1, "fn": 0}
    score["certificates"] = {"tp": 1, "fp": 0, "fn": 1}
    assert cv_f1(score) == 2 / 3
