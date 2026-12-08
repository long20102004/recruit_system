"""Synthetic tests: no actual CV or personal information."""

import pytest

from eval.dataset import Sample
from eval.diagnose_v7b import analyze, classify_error, field_items, manual_review, match_items, score_all
from eval.metrics import score_sample


@pytest.mark.parametrize(
    "field,kind,value,text,opposite,supported,expected",
    [
        ("languages", "FP", "English", "Good English reading", [], True, "i"),
        ("languages", "FN", "Tiếng Anh", "English", ["English"], False, "i"),
        ("languages", "FP", "Python", "Languages: Python", [], False, "iv"),
        ("languages", "FP", "Làm việc nhóm", "Làm việc nhóm", [], False, "iv"),
        ("languages", "FN", "English", "English B1", [], False, "ii"),
        ("languages", "FP", "Japanese", "English B1", [], False, "iii"),
        ("experience.company", "FN", "Lab/ University", "Lab/ University", ["Lab"], False, "i"),
        ("experience.company", "FP", "Demo Project", "Demo Project", [], False, "iv"),
        ("certificates", "FP", "Example", "Example certificate", [], False, "v"),
    ],
)
def test_classify(field, kind, value, text, opposite, supported, expected):
    category, reason = classify_error(field, kind, value, cv_text=text,
                                      opposite=opposite, convention_supported=supported)
    assert category == expected
    assert reason


@pytest.mark.parametrize("field", ["experience.company", "languages", "certificates", "honours"])
def test_matcher_counts_agree_with_score_sample(field):
    def profile(items):
        if field == "experience.company":
            return {"experience": [{"company": x} for x in items]}
        if field == "languages":
            return {"languages": [{"language": x} for x in items]}
        return {field: items}
    p, g = profile(["Example Lab", "EXAMPLE LAB", "Other", None]), profile(["Example Lab", "Missing"])
    detail = match_items(field_items(p, field), field_items(g, field), field)
    assert {k: detail[k] for k in ("tp", "fp", "fn")} == score_sample(p, g, "")[field]
    assert len(detail["FP"]) == detail["fp"]
    assert len(detail["FN"]) == detail["fn"]


def test_review_boundary_and_label_removal():
    assert manual_review("pdf-038", "experience.company", "FP", "Computing, Thực Tập Sinh", "iii", "")[0] == "iv"
    assert manual_review("pdf-119", "experience.company", "FN", "FPT University", "ii", "")[0] == "i"
    assert manual_review("pdf-040", "languages", "FP", "English", "v", "")[0] == "i"
    assert manual_review("pdf-064", "languages", "FP", "English", "iii", "")[0] == "i"
    assert manual_review("pdf-007", "experience.company", "FP", "Synthetic", "iv", "")[0] == "iii"


def test_company_matching_keeps_duplicates_but_language_sets_do_not():
    assert match_items(["Example", "Example"], ["Example"], "experience.company")["fp"] == 1
    assert match_items(["English", "ENGLISH"], ["English"], "languages")["fp"] == 0


def test_analysis_tracks_fixes_other_model_persistence_and_label_support():
    # Synthetic third-model input is heuristic-only even for a primary field.
    s = Sample("synthetic", "English; Demo Project", {"languages": []}, {})
    new = Sample("synthetic", s.cv_text, {"languages": [{"language": "English"}]}, {})
    company = {"experience": [{"company": "Demo Project"}]}
    language = {"languages": [{"language": "English"}]}
    profiles = {
        "A": {"base": {s.id: company}, "v7aug2": {s.id: company}, "v7aug": {s.id: language}},
        "B": {"base": {s.id: {}}, "v7aug2": {s.id: company}, "v7aug": {s.id: language}},
    }
    predictions = {m: {s.id: {"data": profiles["A"][m][s.id], "status": 200}}
                   for m in profiles["A"]}
    result = analyze([s], {s.id: new}, predictions, profiles)
    t = next(t for t in result["postprocess_transitions"]
             if t["model"] == "base" and t["field"] == "experience.company")
    assert len(t["changes"]) == 1
    assert t["changes"][0]["state"] == "fixed"
    assert t["changes"][0]["other_status"] == "persists"
    r = next(r for r in result["records"]
             if r["model"] == "v7aug" and r["field"] == "languages" and r["variant"] == "A")
    assert r["counts"] == {"tp": 0, "fp": 1, "fn": 0}
    assert r["counts_v7conv"] == {"tp": 1, "fp": 0, "fn": 0}
    assert r["errors"][0]["category"] == "i"
    assert r["errors"][0]["manually_reviewed"] is False


def test_optional_model_names_both_labels_and_paired_bootstrap():
    gold = {"languages": [{"language": "English"}]}
    sample = Sample("synthetic", "English", gold, {})
    models = ("custom_prompt_v7", "custom_cpu_v4")
    predictions = {m: {} for m in models}
    profiles = {v: {m: {sample.id: gold} for m in models} for v in "AB"}
    result = score_all({"old": [sample], "v7conv": [sample]}, predictions, profiles,
                       rounds=10, seed=20261130)
    assert result["rounds"] == 10
    for label in ("old", "v7conv"):
        for variant in "AB":
            block = result["sets"][label]["variants"][variant]
            assert set(block["values"]) == set(models)
            entry = block["diff_ci95"]["custom_cpu_v4-custom_prompt_v7"]["languages F1"]
            assert entry == {"diff": 0.0, "ci95": (0.0, 0.0)}
    for variant in "AB":
        for model in models:
            assert result["label_changes"][variant][model]["languages F1"]["ci95"] == (0.0, 0.0)
