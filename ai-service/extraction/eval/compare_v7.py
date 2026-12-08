"""So sánh các mô hình trên nhóm reviewed_unseen."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from eval.compare_models import bootstrap, fmt, load_predictions, runtime, values
from eval.dataset import load_split
from eval.metrics import score_sample
from eval.variants import VARIANTS, get_kb

MODELS = ("base", "v4", "v7real", "v7aug")
PAIRS = ("v7real-v4", "v7aug-v4", "v7aug-v7real", "v7real-base", "v7aug-base")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default="data/ft_compare")
    ap.add_argument("--run", default="data/ft_compare/run_v7")
    ap.add_argument("--gold", default=None, help="tệp nhãn test (mặc định <data>/gold_reviewed_unseen.jsonl)")
    ap.add_argument("--out", default=None, help="thư mục ghi report/results/claims (mặc định --run)")
    ap.add_argument("--models", nargs="+", choices=MODELS, default=list(MODELS))
    ap.add_argument("--pairs", nargs="+", default=list(PAIRS))
    ap.add_argument("--rounds", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261130)
    args = ap.parse_args()
    if args.rounds < 1:
        ap.error("--rounds phải lớn hơn 0")
    pairs = []
    for pair in args.pairs:
        parts = pair.split("-")
        if len(parts) != 2 or any(m not in args.models for m in parts):
            ap.error(f"Cặp không hợp lệ hoặc thiếu mô hình trong --models: {pair}")
        pairs.append((pair, *parts))

    data, run = Path(args.data), Path(args.run)
    samples = load_split(Path(args.gold) if args.gold else data / "gold_reviewed_unseen.jsonl")
    if not samples:
        raise SystemExit("Không có mẫu reviewed_unseen hợp lệ.")
    preds = {}
    for model in args.models:
        path = run / model / "all_pdf" / "predictions.jsonl"
        preds[model] = load_predictions(path) if path.exists() else {}
    missing = {m: len({s.id for s in samples} - preds[m].keys()) for m in args.models}
    if any(missing.values()):
        raise SystemExit(f"Thiếu dự đoán theo mô hình: {missing}.")

    env_path = run / "env.json"
    env = json.loads(env_path.read_text(encoding="utf-8")) if env_path.exists() else {}
    linker = getattr(get_kb(), "linker", None)
    results = {"env": env, "rounds": args.rounds, "seed": args.seed,
               "sets": {"reviewed_unseen": {"n": len(samples), "variants": {}}}}
    block = results["sets"]["reviewed_unseen"]
    md = ["# So sánh mô hình gốc, v4 và v7", "",
          f"- Môi trường: {env or 'chưa ghi'}",
          f"- CV chưa thấy, nhãn đã rà soát: {len(samples)} CV; đầu vào là bản đã ẩn danh.",
          "- v7 dùng prompt v7; base/v4 dùng prompt của v4. Cùng llama.cpp Q4_K_M, giải mã tham lam.",
          "- Nhãn v7 do gpt-6.1-terra gán và Claude rà soát; nhãn test là nhãn đã rà soát của bộ cũ. Quy ước có thể khác nhãn v7 ở giải thưởng/chứng chỉ/ngoại ngữ.",
          f"- Khoảng tin cậy 95%: bootstrap ghép cặp {args.rounds} lần, seed {args.seed}. In đậm khi khoảng không chứa 0.",
          "- `hallucination_rate` chỉ tính trên giá trị có trong đầu ra; đọc cùng `valid_rate` và F1.", ""]
    claims = []
    for variant, label in (("A", "Đầu ra trực tiếp của mô hình"), ("B", "Sau tầng hậu kiểm")):
        scores = {}
        for model in args.models:
            scores[model] = []
            for sample in samples:
                rec = preds[model][sample.id]
                pred = VARIANTS[variant](rec.get("data"), sample.cv_text) if rec["status"] == 200 else None
                scores[model].append(score_sample(pred, sample.gold, sample.cv_text, linker=linker))
        vals = {model: values(scores[model]) for model in args.models}
        differences = {}
        for pair, x, y in pairs:
            ci = bootstrap(scores[y], scores[x], args.rounds, args.seed)
            differences[pair] = {
                name: {"diff": None if vals[x][name] is None or vals[y][name] is None
                       else vals[x][name] - vals[y][name],
                       "ci95": ci.get(name)}
                for name in vals[x]
            }
        block["variants"][variant] = {"values": vals, "diff_ci95": differences}
        md += [f"### {label} (biến thể {variant})", "",
               "| Chỉ số | " + " | ".join(args.models) + " |",
               "|---|" + "---:|" * len(args.models)]
        for name in vals[args.models[0]]:
            md.append(f"| {name} | " + " | ".join(fmt(vals[m][name]) for m in args.models) + " |")
            for model in args.models:
                value = vals[model][name]
                if value is not None:
                    claims.append((f"ft7-{variant}-{model}-{name}".replace(" ", "_"), fmt(value)))
        md += ["", "| Chỉ số | " + " | ".join(args.pairs) + " |",
               "|---|" + "---:|" * len(args.pairs)]
        for name in vals[args.models[0]]:
            cells = []
            for pair, _, _ in pairs:
                entry = differences[pair][name]
                lo, hi = entry["ci95"] or (None, None)
                text = f"{fmt(entry['diff'])} [{fmt(lo)}; {fmt(hi)}]"
                if lo is not None and (lo > 0 or hi < 0):
                    text = f"**{text}**"
                cells.append(text)
                if entry["diff"] is not None:
                    claims.append((f"ft7-{variant}-{pair}-{name}-diff".replace(" ", "_"), fmt(entry["diff"])))
            md.append(f"| {name} | " + " | ".join(cells) + " |")
        md.append("")
    block["runtime"] = {m: runtime([preds[m][s.id] for s in samples]) for m in args.models}
    md += ["### Vận hành", "", "| Vận hành | " + " | ".join(args.models) + " |",
           "|---|" + "---:|" * len(args.models)]
    for name in block["runtime"][args.models[0]]:
        row = [block["runtime"][m][name] for m in args.models]
        md.append(f"| {name} | " + " | ".join(fmt(v, 2) if isinstance(v, float) or v is None else str(v) for v in row) + " |")
    md.append("")
    report = "\n".join(md)
    out = Path(args.out) if args.out else run
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(report, encoding="utf-8")
    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    with (out / "claims.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "value", "source", "verified"])
        writer.writerows((key, value, str(out / "results.json"), "") for key, value in claims)
    print(report)


if __name__ == "__main__":
    main()
