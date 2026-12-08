from eval.gap_analysis_v8 import extra_bootstrap, extra_score, f1, feature_counts, features


def test_extra_set_normalization_and_f1():
    pred = {"education": [{"major": "Computer Science"}, {"major": "computer science"}]}
    gold = {"education": [{"major": "COMPUTER SCIENCE"}, {"major": "Math"}]}
    score = extra_score(pred, gold, "education.major")
    assert score == {"tp": 1, "fp": 0, "fn": 1}
    assert f1([score]) == 2 / 3


def test_bootstrap_is_paired_and_deterministic():
    a = [{"tp": 1, "fp": 0, "fn": 0}, {"tp": 0, "fp": 1, "fn": 1}]
    assert extra_bootstrap(a, a, 100, 7) == [0.0, 0.0]
    assert extra_bootstrap(a, a, 100, 7) == extra_bootstrap(a, a, 100, 7)


def test_train_count_uses_unique_real_documents():
    rows = [
        {"source": "real", "doc": "x", "input": "github.com/a", "output": "{}"},
        {"source": "real", "doc": "x", "input": "github.com/b", "output": "{}"},
        {"source": "synth", "doc": "y", "input": "github.com/c", "output": "{}"},
    ]
    assert feature_counts(rows)["github_text"] == {"train_rows": 3, "real_unique_docs": 1}
    assert features("", {})["multi_company"] is False
