"""Kiem loc cap, hai model, isotonic va dinh tinh tren du lieu nho."""

import numpy as np

from cvmatch.evaluation.train_ranker import fit_isotonic, train_ranker
from cvmatch.stage3_score_and_rank.step4_features import FeatureRow
from cvmatch.stage3_score_and_rank.step5_ranker_model import Ranker
from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES, FEATURES


def test_train_both_models_and_reload(tmp_path):
    rows = []
    for jd in range(11):
        split = "train" if jd < 9 else "dev" if jd < 10 else "test"
        for cv in range(13):
            grade = None if cv == 12 else 0 if jd == 8 else cv % 4
            values = dict.fromkeys(ALL_FEATURES, None)
            values.update(required_skill_coverage=cv % 4 / 3, responsibility_coverage=cv % 4 / 3, months_since_relevant=120 - 40 * (cv % 4), months_since_relevant_kb=120 - 40 * (cv % 4))
            rows.append({"jd_id": str(jd), "cv_id": str(cv), "grade": grade,
                         "split": split, "label_source": "fixture", **values})
    first, second = tmp_path / "first", tmp_path / "second"
    result = train_ranker(rows, first, "unit")
    assert result == train_ranker(list(reversed(rows)), second, "unit")
    assert [(c["pairs"], c["jds"]) for c in result["counts"].values()] == [(96, 8), (12, 1), (12, 1)]
    assert len(list(first.iterdir())) == 4
    for path in first.iterdir():
        assert path.read_bytes() == (second / path.name).read_bytes()
    for model, columns in FEATURES.items():
        ranker = Ranker.load(first, model, "unit")
        assert tuple(ranker.booster.feature_name()) == columns
        low, high = ranker.predict([FeatureRow({f: row[f] for f in ALL_FEATURES}, {}) for row in rows[:4:3]])
        assert low.raw_score < high.raw_score
        assert 0 <= ranker.calibration.predict(low.raw_score) <= ranker.calibration.predict(high.raw_score) <= 1


def test_isotonic_combines_ties_and_uses_grade_two():
    knots, fitted = fit_isotonic([-1, -1, 0, 1], [0, 2, 1, 3])
    np.testing.assert_array_equal(knots, [-1, 0, 1])
    np.testing.assert_allclose(fitted, [1 / 3, 1 / 3, 1])
