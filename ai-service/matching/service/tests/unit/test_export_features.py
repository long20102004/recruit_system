"""Kiem JSONL cap da gan nhan va dau ra feature."""

import csv
import json
from uuid import UUID

import pytest

from cvmatch.evaluation.export_features import COLUMNS, read_pairs, write_features
from cvmatch.stage3_score_and_rank.feature_list import FEATURES_F


def test_pairs_and_csv_preserve_insufficient(tmp_path):
    pair = {"jd_id": "jd", "cv_id": str(UUID(int=1)), "grade": None, "label_source": "llm", "split": "dev"}
    pairs = tmp_path / "pairs.jsonl"
    pairs.write_text(json.dumps(pair) + "\n", encoding="utf-8")
    assert read_pairs(pairs) == [pair]

    out = tmp_path / "features.csv"
    write_features(out, [{**pair, **dict.fromkeys(FEATURES_F), "responsibility_coverage": 0.0, "missing_reason": '{"title_match":"insufficient"}'}])
    with out.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        assert tuple(reader.fieldnames) == COLUMNS
        row = next(reader)
        assert row["grade"] == "" and row["responsibility_coverage"] == "0.0" and row["title_match"] == ""
        assert json.loads(row["missing_reason"]) == {"title_match": "insufficient"}

    pairs.write_text((json.dumps(pair) + "\n") * 2, encoding="utf-8")
    with pytest.raises(ValueError, match="cap trung"):
        read_pairs(pairs)
