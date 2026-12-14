"""Chấm lại base và v8 với nhãn người rà, trên dự đoán đã lưu (không chạy mô hình, không cần GPU).

    cd ai-service/extraction && .venv/bin/python -m tools.label_review.rescore
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from eval.compare_models import bootstrap, fmt, load_predictions, values
from eval.dataset import load_split
from eval.metrics import score_sample
from eval.variants import VARIANTS, get_kb

ROOT = Path(__file__).resolve().parents[2]
TEST = ROOT / "data/retrain_v8/test50"
RUN = ROOT / "data/ft_compare/run_v8/gguf"


def score(gold: Path, rounds: int, seed: int, run: Path = RUN) -> dict:
    samples, linker = load_split(gold), getattr(get_kb(), "linker", None)
    preds = {m: load_predictions(run / m / "test50/predictions.jsonl") for m in ("base", "v8")}
    out = {"n": len(samples), "rounds": rounds, "seed": seed, "variants": {}}
    for variant in "AB":
        s = {m: [score_sample(VARIANTS[variant](p[x.id].get("data"), x.cv_text) if p[x.id]["status"] == 200 else None,
                              x.gold, x.cv_text, linker=linker) for x in samples] for m, p in preds.items()}
        vals = {m: values(v) for m, v in s.items()}
        ci = bootstrap(s["base"], s["v8"], rounds, seed)
        out["variants"][variant] = {"values": vals, "diff_ci95": {
            k: {"diff": None if None in (vals["v8"][k], vals["base"][k]) else vals["v8"][k] - vals["base"][k],
                "ci95": ci.get(k)} for k in vals["v8"]}}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gold", type=Path, default=TEST / "human_review/gold_human.jsonl")
    ap.add_argument("--out", type=Path, default=TEST / "human_review/rescore")
    ap.add_argument("--run", type=Path, default=RUN, help="thư mục chứa base/ và v8/ (dự đoán đã lưu)")
    ap.add_argument("--rounds", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261130)
    args = ap.parse_args()
    if not args.gold.exists():
        raise SystemExit(f"Chưa có {args.gold}. Rà đủ 50 CV rồi bấm “Xuất nhãn” trong giao diện.")
    old, new = (score(g, args.rounds, args.seed, args.run) for g in (TEST / "gold.jsonl", args.gold))
    md = [f"# Chấm lại với nhãn người rà ({new['n']} CV)", ""]
    for variant, title in (("A", "Trước hậu kiểm"), ("B", "Sau hậu kiểm")):
        a, b = old["variants"][variant], new["variants"][variant]
        md += [f"## {title}", "", "| Chỉ số | base: nhãn cũ → mới | v8: nhãn cũ → mới | v8 − base, nhãn mới [KTC 95%] |", "|---|---|---|---|"]
        for k in b["values"]["v8"]:
            d = b["diff_ci95"][k]
            lo, hi = d["ci95"] or (None, None)
            text = f"{fmt(d['diff'])} [{fmt(lo)}; {fmt(hi)}]"
            md.append(f"| {k} | " + " | ".join(f"{fmt(a['values'][m][k])} → {fmt(b['values'][m][k])}" for m in ("base", "v8"))
                      + f" | {f'**{text}**' if lo is not None and (lo > 0 or hi < 0) else text} |")
        md.append("")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "results.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (args.out / "report.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
