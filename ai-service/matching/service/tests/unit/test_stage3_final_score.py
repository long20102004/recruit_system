"""Band, thu tu, hieu chinh va kiem schema model."""

import json
from shutil import copyfile

import numpy as np
import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus
from cvmatch.stage3_score_and_rank.step4_features import FeatureRow
from cvmatch.stage3_score_and_rank.step5_ranker_model import Ranker
from cvmatch.stage3_score_and_rank.feature_list import FEATURES_F
from cvmatch.stage3_score_and_rank.step6_final_score import Isotonic, sort_results, final_score


@pytest.mark.parametrize(("p", "band"), [(0.39, "low"), (0.4, "mid"), (0.69, "mid"), (0.7, "high")])
def test_bands(p, band):
    scored = final_score("x", p, Isotonic((0, 1), (0, 1)), [], {})
    assert (scored.display_score, scored.band) == (round(100 * p), band)


def test_order_gate_and_ties():
    criteria = [Criterion("S1", "skill_group", True, critical=True)]
    iso = Isotonic((0, 1), (0.75, 0.75))

    def row(item, raw, status):
        return final_score(item, raw, iso, criteria, {"S1": CriterionStatus("S1", status)})

    rows = sort_results([row("b", 0.3, "met"), row("z", 0.8, "not_met"),
                  row("a", 0.3, "unknown"), row("j", 0.5, "met"), row("q", 0.7, "not_met")])
    assert [r.item_id for r in rows] == ["j", "a", "b", "z", "q"]
    assert [r.rank for r in rows] == list(range(1, 6))
    assert rows[1].verify_criteria == ("S1",)
    assert rows[3].gated and rows[3].cap_applied and rows[3].flags == ("critical_not_met",)
    assert rows[3].display_score == 75


def test_order_by_band_keeps_soft_gate_soft():
    """F10: CV bi chan (band toi da mid) van dung tren CV qua cong nhung band thap."""
    from types import SimpleNamespace

    gate = SimpleNamespace(hard_types=["education"], duration_tolerance_months=12, band_cap="mid")
    criteria = [Criterion("E1", "education", True)]
    iso = Isotonic((0, 1), (0, 1))

    def row(item, p, status):
        return final_score(item, p, iso, criteria, {"E1": CriterionStatus("E1", status)}, gate=gate)

    rows = sort_results([row("pass_low", 0.2, "met"), row("blocked", 0.9, "not_met"), row("pass_mid", 0.5, "met"),
                  row("pass_high", 0.8, "met")])
    assert [(r.item_id, r.band) for r in rows] == [("pass_high", "high"), ("pass_mid", "mid"),
                                                   ("blocked", "mid"), ("pass_low", "low")]


def test_isotonic_interpolation_endpoints_and_monotone():
    iso = Isotonic((-1, 0, 2, 3), (0.1, 0.4, 0.4, 0.9))
    values = [iso.predict(x) for x in (-2, -1, -0.5, 0, 1, 2, 2.5, 3, 5)]
    assert values == pytest.approx([0.1, 0.1, 0.25, 0.4, 0.4, 0.4, 0.65, 0.9, 0.9])
    with pytest.raises(ValueError, match="isotonic"):
        Isotonic((0, 1), (0.9, 0.1))


def test_ranker_schema_and_native_missing(tmp_path):
    settings = load_settings()
    source = settings.config_dir / settings.rerank.ranker.model_dir
    ranker = Ranker.load(source, "F", "dev-fixture")
    assert ranker.feature_schema == "rerank-12"
    row = FeatureRow(dict.fromkeys(FEATURES_F), dict.fromkeys(FEATURES_F, "insufficient"))
    prediction, = ranker.predict([row])
    assert len(prediction.contrib_top.pos) <= 3 and len(prediction.contrib_top.neg) <= 3
    assert ranker.predict([row, row]) == [prediction, prediction]

    model_path = tmp_path / "lgbm-F-mismatch.txt"
    iso_path = tmp_path / "iso-F-mismatch.json"
    copyfile(source / "lgbm-F-dev-fixture.txt", model_path)
    iso = json.loads((source / "iso-F-dev-fixture.json").read_text(encoding="utf-8"))
    iso["feature_schema"] = "rerank-22"
    iso_path.write_text(json.dumps(iso), encoding="utf-8")
    with pytest.raises(ValueError, match="feature_schema"):
        Ranker.load(tmp_path, "F", "mismatch")
    iso["feature_schema"] = "rerank-L8"
    iso_path.write_text(json.dumps(iso), encoding="utf-8")
    copyfile(source / "lgbm-L-dev-fixture.txt", model_path)
    with pytest.raises(ValueError, match="feature_schema"):
        Ranker.load(tmp_path, "F", "mismatch")

def test_ranker_rejects_unknown_feature_schema(tmp_path):
    settings = load_settings()
    source = settings.config_dir / settings.rerank.ranker.model_dir
    model = (source / "lgbm-F-dev-fixture.txt").read_text(encoding="utf-8")
    iso = json.loads((source / "iso-F-dev-fixture.json").read_text(encoding="utf-8"))
    iso["feature_schema"] = "rerank-unknown"
    (tmp_path / "lgbm-F-unknown.txt").write_text(
        model.replace("# feature_schema=rerank-12", "# feature_schema=rerank-unknown"), encoding="utf-8")
    (tmp_path / "iso-F-unknown.json").write_text(json.dumps(iso), encoding="utf-8")
    with pytest.raises(ValueError, match="feature_schema.*rerank-unknown"):
        Ranker.load(tmp_path, "F", "unknown")
