"""Chấm lại dự đoán đã lưu của mô hình gốc và v9 trên test 60 CV; không chạy mô hình.

    cd ai-service/extraction && .venv/bin/python -m eval.compare_v9
Ghi evidence/ft-compare-v9/results.json (giá trị, chênh lệch, KTC bootstrap ghép cặp, phân bố F1 theo CV).
"""
import argparse
import json
from pathlib import Path

from eval.chart_data import cv_f1
from eval.compare_models import bootstrap, load_predictions, values
from eval.dataset import load_split
from eval.metrics import score_sample
from eval.variants import VARIANTS, get_kb

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "data/retrain_v9/run_v9_full_train"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gold", default=str(ROOT / "data/retrain_v9/test.jsonl"))
    ap.add_argument("--base", default=str(RUN / "base_v9/eval_fixed_test/predictions.jsonl"))
    ap.add_argument("--tuned", default=str(RUN / "eval_fixed_test/predictions.jsonl"))
    ap.add_argument("--out", default=str(ROOT.parents[1] / "evidence/ft-compare-v9/results.json"))
    ap.add_argument("--rounds", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261214)
    args = ap.parse_args()
    samples = load_split(Path(args.gold))
    preds = {"base": load_predictions(Path(args.base)), "v9": load_predictions(Path(args.tuned))}
    missing = {m: len({s.id for s in samples} - p.keys()) for m, p in preds.items()}
    if any(missing.values()):
        raise SystemExit(f"Thiếu dự đoán: {missing}")
    linker = getattr(get_kb(), "linker", None)
    out = {"n": len(samples), "rounds": args.rounds, "seed": args.seed, "variants": {}, "per_cv": {}}
    for variant in "ABC":
        scores = {}
        for m in preds:
            scores[m] = []
            for s in samples:
                rec = preds[m][s.id]
                pred = VARIANTS[variant](rec.get("data"), s.cv_text) if rec["status"] == 200 else None
                scores[m].append(score_sample(pred, s.gold, s.cv_text, linker=linker))
        vals = {m: values(scores[m]) for m in scores}
        ci = bootstrap(scores["base"], scores["v9"], args.rounds, args.seed)
        out["variants"][variant] = {
            "values": vals,
            "diff": {k: None if vals["base"][k] is None or vals["v9"][k] is None else vals["v9"][k] - vals["base"][k] for k in vals["base"]},
            "ci95": {k: list(v) for k, v in ci.items()}}
        f1 = {m: [cv_f1(x) for x in scores[m]] for m in scores}
        out["per_cv"][variant] = {m: {"mean": sum(v for v in f1[m] if v is not None) / sum(v is not None for v in f1[m]),
                                      "ge_0.8": sum(v is not None and v >= 0.8 for v in f1[m]),
                                      "lt_0.5": sum(v is not None and v < 0.5 for v in f1[m]), "f1": f1[m]} for m in f1}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for v in "AB":
        d = out["variants"][v]
        print(v, "macro base %.3f v9 %.3f diff %+.3f ci %s" % (d["values"]["base"]["F1 trung bình (macro)"], d["values"]["v9"]["F1 trung bình (macro)"], d["diff"]["F1 trung bình (macro)"], [round(x, 3) for x in d["ci95"]["F1 trung bình (macro)"]]),
              "| hall", round(d["values"]["base"]["hallucination_rate"], 3), round(d["values"]["v9"]["hallucination_rate"], 3))
        print("  per-CV ge0.8", {m: out["per_cv"][v][m]["ge_0.8"] for m in preds}, "lt0.5", {m: out["per_cv"][v][m]["lt_0.5"] for m in preds}, "mean", {m: round(out["per_cv"][v][m]["mean"], 3) for m in preds})


if __name__ == "__main__":
    main()
