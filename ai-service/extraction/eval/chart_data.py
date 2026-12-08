"""Export the numbers behind the CV-extraction charts of the thesis (feature: base vs v4).

    python -m eval.chart_data --out ../../evidence/ft-compare/chart_data.json

Reads local, gitignored data (training set, training log, saved predictions) and writes plain
numbers only: no CV text, no id, no extracted value. No model is run: predictions are the saved ones.
Stops if the rescored totals differ from evidence/ft-compare/results.json.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from tokenizers import Tokenizer

from eval.allpdf_dataset import read_jsonl
from eval.compare_models import MODELS, load_predictions, values
from eval.dataset import load_split
from eval.metrics import score_sample
from eval.variants import VARIANTS, get_kb

ROOT = Path(__file__).resolve().parents[1]
LIST_FIELDS = ("experience.company", "experience.job_title", "education.school", "personal_projects.name",
               "skills", "certificates", "honours", "languages.language")


def cv_f1(score: dict) -> float | None:
    """Micro F1 of one CV over the eight list fields; None when neither side has any value."""
    tp, fp, fn = (sum(score[f][k] for f in LIST_FIELDS) for k in ("tp", "fp", "fn"))
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT.parents[1] / "evidence/ft-compare/chart_data.json"))
    args = ap.parse_args()
    data = ROOT / "data"
    reference = json.loads((ROOT.parents[1] / "evidence/ft-compare/results.json").read_text())

    tok = Tokenizer.from_file(str(ROOT / "checkpoint-v4/tokenizer.json"))
    train = read_jsonl(data / "retrain_v4/train.jsonl")
    summary = json.loads((data / "retrain_v4/summary.json").read_text())
    lengths = [len(tok.encode(r["prompt"] + r["completion"]).ids) for r in train]
    sources = dict(Counter(r["source"].split(":")[0] for r in train))
    if sources != summary["train_by_source"] or max(lengths) != summary["tokens"]["train"]["max_total"]:
        raise SystemExit("Training set does not match retrain_v4/summary.json")
    grid = Counter(tuple(r["source"].split(":")[1:]) for r in train if r["source"].startswith("generated:"))
    log = json.loads((data / "finetune_output_v4/train_log.json").read_text())

    linker = getattr(get_kb(), "linker", None)
    samples = [s for g in ("reviewed_unseen", "bot_unseen") for s in load_split(data / f"ft_compare/gold_{g}.jsonl")]
    out = {
        "training": {"by_source": sources, "generated_by_layout_level": [[*k, n] for k, n in sorted(grid.items())],
                     "max_len": summary["max_len"], "token_lengths": sorted(lengths),
                     "train_loss": log["train_loss"], "dev_loss": log["dev_loss"]},
        "test_counts": reference["summary"]["counts"],
        "per_cv": {"n": len(samples), "f1": {"A": {}, "B": {}}, "runtime": {}},
    }
    for m in MODELS:
        preds = load_predictions(data / f"ft_compare/run/{m}/all_pdf/predictions.jsonl")
        for v in ("A", "B"):
            scores = [score_sample(VARIANTS[v](preds[s.id].get("data"), s.cv_text) if preds[s.id]["status"] == 200 else None,
                                   s.gold, s.cv_text, linker=linker) for s in samples]
            ref = reference["sets"]["all_unseen"]["variants"][v]["values"][m]
            got = values(scores)
            if any(abs(got[k] - ref[k]) > 1e-9 for k in ref):
                raise SystemExit(f"Rescored {m}/{v} differs from results.json")
            out["per_cv"]["f1"][v][m] = [cv_f1(s) for s in scores]
        out["per_cv"]["runtime"][m] = [
            {"tokens": r["output_tokens"], "latency_s": r["latency_s"], "stop": r["truncated"]}
            for r in (preds[s.id] for s in samples)]
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
