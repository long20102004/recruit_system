"""Score the base and the fine-tuned model on the all_pdf groups and write the report.

    python -m eval.compare_models --data data/ft_compare --run data/ft_compare/run

Reads <run>/base/all_pdf/predictions.jsonl and <run>/v4/all_pdf/predictions.jsonl (eval.run_models)
and writes report.md, results.json and claims.csv. Both models get the same text, the same prompt,
greedy decoding, the same parser and the same scorer. Differences come with a 95% paired bootstrap
interval (CVs resampled, same resample for both models). No CV content in the output.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import random
from typing import Any

from eval.dataset import load_split
from eval.metrics import aggregate, score_sample
from eval.variants import VARIANTS, get_kb

MODELS = ("base", "v4")
F1_FIELDS = ("experience.company", "experience.job_title", "education.school", "personal_projects.name",
             "skills", "skills_canonical", "certificates", "honours", "languages")
ACC_FIELDS = ("full_name", "email", "phone", "github_url")
SETS = (
    ("reviewed_unseen", ("reviewed_unseen",), "CV chưa thấy, nhãn đã rà soát (kết quả chính)"),
    ("all_unseen", ("reviewed_unseen", "bot_unseen"), "Toàn bộ CV chưa thấy, gồm nhãn do công cụ gán"),
    ("seen", ("seen",), "CV đã dùng để huấn luyện v4 (chỉ tham khảo, không dùng để kết luận)"),
)


def values(scores: list[dict], latencies: list[float] | None = None) -> dict[str, float | None]:
    agg = aggregate(scores, latencies)
    out: dict[str, Any] = {"valid_rate": agg["valid_rate"], "hallucination_rate": agg["hallucination_rate"]}
    for f in F1_FIELDS:
        out[f"{f} F1"] = agg["fields"].get(f, {}).get("f1")
    present = [out[f"{f} F1"] for f in F1_FIELDS if f != "skills_canonical"]
    out["F1 trung bình (macro)"] = sum(v or 0.0 for v in present) / len(present)
    for f in ACC_FIELDS:
        out[f"{f} Acc"] = agg["scalars"][f]["accuracy"]
    return out


def bootstrap(base: list[dict], tuned: list[dict], rounds: int, seed: int) -> dict[str, tuple[float, float]]:
    rng = random.Random(seed)
    n = len(base)
    diffs: dict[str, list[float]] = {}
    for _ in range(rounds):
        pick = [rng.randrange(n) for _ in range(n)]
        a, b = values([base[i] for i in pick]), values([tuned[i] for i in pick])
        for key in a:
            if a[key] is not None and b[key] is not None:
                diffs.setdefault(key, []).append(b[key] - a[key])
    out = {}
    for key, d in diffs.items():
        d.sort()
        out[key] = (d[int(0.025 * (len(d) - 1))], d[int(0.975 * (len(d) - 1))])
    return out


def load_predictions(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8") as f:
        return {r["id"]: r for r in (json.loads(line) for line in f if line.strip())}


def runtime(records: list[dict]) -> dict[str, Any]:
    lat = sorted(r["latency_s"] for r in records)
    tokens = [r["output_tokens"] for r in records if r.get("output_tokens")]
    return {
        "latency_mean_s": sum(lat) / len(lat), "latency_p50_s": lat[len(lat) // 2],
        "latency_p95_s": lat[min(len(lat) - 1, int(0.95 * len(lat)))],
        "output_tokens_mean": sum(tokens) / len(tokens) if tokens else None,
        "truncated_or_looped": sum(1 for r in records if r.get("truncated")),
        "failed": sum(1 for r in records if r["status"] != 200),
    }


def fmt(v: float | None, digits: int = 3) -> str:
    return "–" if v is None else f"{v:.{digits}f}".replace(".", ",")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default="data/ft_compare")
    ap.add_argument("--run", default="data/ft_compare/run")
    ap.add_argument("--rounds", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--allow-missing", action="store_true", help="score a partial run (smoke test only)")
    args = ap.parse_args()
    data, run = Path(args.data), Path(args.run)
    summary = json.loads((data / "summary.json").read_text())
    env_path = run / "env.json"
    env = json.loads(env_path.read_text()) if env_path.exists() else {}
    linker = getattr(get_kb(), "linker", None)
    preds = {m: load_predictions(run / m / "all_pdf" / "predictions.jsonl") for m in MODELS}

    missing = {m: summary["cases"] - len(preds[m]) for m in MODELS}
    if any(missing.values()) and not args.allow_missing:
        raise SystemExit(f"Thiếu dự đoán: {missing}. Chạy tiếp eval.run_models (chạy lại sẽ bỏ qua CV đã xong).")

    results: dict[str, Any] = {"summary": {k: summary[k] for k in ("pdfs", "cases", "counts", "cases_sha256")},
                               "env": env, "rounds": args.rounds, "seed": args.seed, "missing": missing, "sets": {}}
    md = ["# So sánh mô hình gốc và mô hình đã tinh chỉnh (v4)", "",
          f"- Dữ liệu: `dataset/all_pdf`, {summary['pdfs']} PDF; phân nhóm: {summary['counts']}",
          "- Hai mô hình: Qwen3-1.7B gốc và v4, cùng Q4_K_M, cùng văn bản, cùng lời nhắc, giải mã tham lam",
          f"- Khoảng tin cậy 95%: bootstrap ghép cặp {args.rounds} lần, seed {args.seed}. In đậm khi khoảng không chứa 0",
          f"- Môi trường: {env or 'chưa ghi'}", ""]
    if any(missing.values()):
        md += [f"**BẢN CHẠY THỬ, THIẾU DỰ ĐOÁN {missing}: KHÔNG DÙNG LÀM KẾT QUẢ.**", ""]
    claims: list[list[str]] = []

    for key, groups, title in SETS:
        samples = [s for g in groups for s in load_split(data / f"gold_{g}.jsonl")]
        samples = [s for s in samples if all(s.id in preds[m] for m in MODELS)]
        if not samples:
            continue
        block: dict[str, Any] = {"n": len(samples), "variants": {}}
        md += [f"## {title} (n = {len(samples)})", ""]
        for variant, label in (("A", "Đầu ra trực tiếp của mô hình"), ("B", "Sau tầng hậu kiểm")):
            scores: dict[str, list[dict]] = {}
            for m in MODELS:
                scores[m] = []
                for s in samples:
                    rec = preds[m][s.id]
                    pred = VARIANTS[variant](rec.get("data"), s.cv_text) if rec["status"] == 200 else None
                    scores[m].append(score_sample(pred, s.gold, s.cv_text, linker=linker))
            vals = {m: values(scores[m]) for m in MODELS}
            ci = bootstrap(scores["base"], scores["v4"], args.rounds, args.seed)
            block["variants"][variant] = {"values": vals, "diff_ci95": ci}
            md += [f"### {label} (biến thể {variant})", "", "| Chỉ số | Gốc | v4 | Chênh | KTC 95% |", "|---|---:|---:|---:|---|"]
            for name in vals["base"]:
                a, b = vals["base"][name], vals["v4"][name]
                diff = None if a is None or b is None else b - a
                lo, hi = ci.get(name, (None, None))
                text = fmt(diff)
                if lo is not None and (lo > 0 or hi < 0):
                    text = f"**{text}**"
                md.append(f"| {name} | {fmt(a)} | {fmt(b)} | {text} | [{fmt(lo)}; {fmt(hi)}] |")
                for m, v in (("base", a), ("v4", b)):
                    if v is not None:
                        claims.append([f"ft-{key}-{variant}-{m}-{name}".replace(" ", "_"), fmt(v)])
            md.append("")
        block["runtime"] = {m: runtime([preds[m][s.id] for s in samples]) for m in MODELS}
        md += ["| Vận hành | Gốc | v4 |", "|---|---:|---:|"]
        for name in block["runtime"]["base"]:
            row = [block["runtime"][m][name] for m in MODELS]
            md.append(f"| {name} | " + " | ".join(fmt(v, 2) if isinstance(v, float) else str(v) for v in row) + " |")
            for m, v in zip(MODELS, row):
                if v is not None:
                    claims.append([f"ft-{key}-{m}-{name}", fmt(v, 2) if isinstance(v, float) else str(v)])
        md.append("")
        results["sets"][key] = block

    md += ["## Lưu ý khi dùng trong quyển", "",
           "- Chỉ kết luận từ CV chưa thấy. Nhóm `bot_unseen` dùng nhãn do công cụ gán, không phải nhãn người rà soát.",
           "- Văn bản là bản đã trích của từng PDF; phần lớn CV 057–210 là ảnh đã OCR. Phép đo không đánh giá bước OCR.",
           "- Một phần CV nhóm bot đã được ẩn danh (thay tên, email, số điện thoại) cả trong văn bản lẫn nhãn.",
           "- Mô hình gốc dùng lời nhắc vốn dùng để huấn luyện v4, không có ví dụ mẫu (zero-shot).",
           "- JSON được sửa lỗi cú pháp bằng json-repair trước khi chấm, như khi phục vụ thật.",
           "- `hallucination_rate` chỉ tính trên giá trị có trong đầu ra: đầu ra rỗng hoặc hỏng không bị tính, nên đọc cùng `valid_rate` và F1.", ""]
    run.mkdir(parents=True, exist_ok=True)
    (run / "report.md").write_text("\n".join(md), encoding="utf-8")
    (run / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    with (run / "claims.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "value", "source", "verified"])
        w.writerows([i, v, "ai-service/extraction/data/ft_compare/run/results.json", ""] for i, v in claims)
    print("\n".join(md))


if __name__ == "__main__":
    main()
