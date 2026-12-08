"""Export aggregate-only chart data for base vs v7aug, without running inference.

    python -m eval.chart_data_v7 --out ../../evidence/ft-compare-v7/chart_data.json
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path

from transformers import AutoTokenizer

from eval.allpdf_dataset import read_jsonl
from eval.chart_data import cv_f1
from eval.compare_v7 import load_predictions, values
from eval.dataset import load_split
from eval.metrics import score_sample
from eval.variants import VARIANTS, get_kb

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT.parents[1] / "evidence/ft-compare-v7"
MODELS = ("base", "v7aug")  # mặc định; --model đổi mô hình tinh chỉnh


def matching_values(got: dict, expected: dict) -> bool:
    if got.keys() != expected.keys():
        return False
    return all((a is None and b is None) or
               (a is not None and b is not None and math.isfinite(a)
                and math.isfinite(b) and abs(a - b) <= 1e-9)
               for a, b in ((got[k], expected[k]) for k in expected))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(EVID / "chart_data.json"))
    parser.add_argument("--evid", default=str(EVID), help="thư mục có results.json để đối chiếu")
    parser.add_argument("--run", default="ft_compare/run_v7", help="thư mục dự đoán, tương đối với data/")
    parser.add_argument("--train-run", default="retrain_v7_runs/full_train_aug")
    parser.add_argument("--train-file", default="train_aug.jsonl")
    parser.add_argument("--model", default="v7aug")
    args = parser.parse_args()
    models = ("base", args.model)
    evid = Path(args.evid)
    data = ROOT / "data"
    summary = json.loads((data / "retrain_v7/summary.json").read_text(encoding="utf-8"))
    reference = json.loads((evid / "results.json").read_text(encoding="utf-8"))
    train = read_jsonl(data / "retrain_v7/full" / args.train_file)
    dev = read_jsonl(data / "retrain_v7/full/dev.jsonl")
    tokenizer = AutoTokenizer.from_pretrained("unsloth/Qwen3-1.7B", local_files_only=True)
    lengths = {"real": [], "aug": [], "dev": []}
    for rows, is_dev in ((train, False), (dev, True)):
        for row in rows:
            group = "dev" if is_dev else ("real" if row["source"] == "real" and not row.get("aug_kind") else "aug")
            lengths[group].append(len(tokenizer.encode(row["prompt"] + row["completion"],
                                                       add_special_tokens=False)))
    lengths = {key: sorted(value) for key, value in lengths.items()}
    splits = summary["splits"]["full"]["splits"]
    if ((args.train_file == "train_aug.jsonl"
         and max(lengths["real"] + lengths["aug"]) != splits["train_aug"]["tokens"]["max"])
            or max(lengths["dev"]) != splits["dev"]["tokens"]["max"]):
        raise SystemExit("Token maxima do not match retrain_v7/summary.json")
    run = data / args.train_run
    log = json.loads((run / "train_log.json").read_text(encoding="utf-8"))
    env = json.loads((run / "env.json").read_text(encoding="utf-8"))
    train_loss = [[r["step"], r["loss"]] for r in log if "loss" in r]
    dev_loss = [[r["step"], r["eval_loss"]] for r in log if "eval_loss" in r]
    samples = load_split(data / "ft_compare/gold_reviewed_unseen.jsonl")
    excluded = Counter(r["reason"] for r in summary["excluded"])
    split = {"fixed_test": len(samples), "overlap": 210 - len(samples) - summary["pool_cvs"],
             "review_excluded": excluded["review_excluded"], "fixed_test_leak": excluded["fixed_test_leak"],
             "train": splits["train"]["cvs"], "dev": splits["dev"]["cvs"]}
    if (sum(split.values()) != 210 or split["overlap"] < 0
            or sum(excluded.values()) != split["review_excluded"] + split["fixed_test_leak"]
            or len(samples) != reference["sets"]["reviewed_unseen"]["n"]):
        raise SystemExit("CV split does not match the reference totals")
    out = {
        "training": {"by_source": dict(sorted(Counter(
                         f"aug:{r['aug_kind']}" if r.get("aug_kind") else r["source"] for r in train).items())),
                     "by_quality": dict(sorted(Counter(r["quality"] for r in train).items())),
                     "dev_by_quality": dict(sorted(Counter(r["quality"] for r in dev).items())),
                     "max_len": summary["max_tokens"], "token_lengths": lengths,
                     "train_loss": train_loss, "dev_loss": dev_loss,
                     "best_step": min(dev_loss, key=lambda x: x[1])[0],
                     "best_checkpoint": Path(env["best_checkpoint"]).name,
                     "steps_per_epoch": env["steps_per_epoch"]},
        "split": split,
        "per_cv": {"n": len(samples), "f1": {"A": {}, "B": {}}, "runtime": {}},
    }
    linker = getattr(get_kb(), "linker", None)
    for model in models:
        preds = load_predictions(data / args.run / model / "all_pdf/predictions.jsonl")
        if any(s.id not in preds for s in samples):
            raise SystemExit(f"Missing predictions for {model}")
        for variant in ("A", "B"):
            scores = [score_sample(VARIANTS[variant](preds[s.id].get("data"), s.cv_text)
                                   if preds[s.id]["status"] == 200 else None,
                                   s.gold, s.cv_text, linker=linker) for s in samples]
            ref = reference["sets"]["reviewed_unseen"]["variants"][variant]["values"][model]
            if not matching_values(values(scores), ref):
                raise SystemExit(f"Rescored {model}/{variant} differs from results.json")
            out["per_cv"]["f1"][variant][model] = [cv_f1(score) for score in scores]
        out["per_cv"]["runtime"][model] = [
            {"tokens": r["output_tokens"], "latency_s": r["latency_s"], "stop": r["truncated"]}
            for r in (preds[s.id] for s in samples)]
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
