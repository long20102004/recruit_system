import csv
import json
import sys

import pytest

from eval import compare_v7


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def setup_data(tmp_path):
    data, run = tmp_path / "input", tmp_path / "run"
    write_jsonl(data / "gold_reviewed_unseen.jsonl", [
        {"id": str(i), "input": "Fake Person", "output": {"personal_info": {"full_name": "Fake Person"}}}
        for i in range(3)
    ])
    for model in compare_v7.MODELS:
        write_jsonl(run / model / "all_pdf" / "predictions.jsonl", [
            {"id": str(i), "status": 200, "data": {"personal_info": {"full_name": "Fake Person" if model.startswith("v7") else "Wrong"}},
             "latency_s": 1.0, "output_tokens": 10, "truncated": False}
            for i in range(3)
        ])
    return data, run


def test_report_and_paired_differences(tmp_path, monkeypatch, capsys):
    data, run = setup_data(tmp_path)
    monkeypatch.setattr(sys, "argv", ["compare_v7", "--data", str(data), "--run", str(run), "--rounds", "10"])
    compare_v7.main()
    assert all((run / name).exists() for name in ("report.md", "results.json", "claims.csv"))
    result = json.loads((run / "results.json").read_text())
    diff = result["sets"]["reviewed_unseen"]["variants"]["A"]["diff_ci95"]["v7real-v4"]["full_name Acc"]
    assert diff["diff"] == 1
    assert diff["ci95"] == [1, 1]
    with (run / "claims.csv").open(encoding="utf-8", newline="") as f:
        claims = list(csv.DictReader(f))
    assert any(c["id"] == "ft7-A-v7real-v4-full_name_Acc-diff" and c["verified"] == "" for c in claims)
    assert capsys.readouterr().out.rstrip() == (run / "report.md").read_text().rstrip()


def test_missing_prediction_exits(tmp_path, monkeypatch):
    data, run = setup_data(tmp_path)
    path = run / "v4" / "all_pdf" / "predictions.jsonl"
    path.write_text("\n".join(path.read_text().splitlines()[:2]) + "\n")
    monkeypatch.setattr(sys, "argv", ["compare_v7", "--data", str(data), "--run", str(run), "--rounds", "2"])
    with pytest.raises(SystemExit, match="'v4': 1"):
        compare_v7.main()
