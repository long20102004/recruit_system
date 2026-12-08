"""Read-only comparison of saved predictions; outputs anonymised aggregate evidence."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random
import re

from app.postprocess.schema import ITEM_KEYS, normalize_profile
from app.postprocess.text_match import normalize
from eval.compare_models import bootstrap, load_predictions, values
from eval.dataset import load_split
from eval.diagnose_v7b import classify_error
from eval.metrics import _match_set, aggregate, score_sample
from eval.variants import VARIANTS, get_kb

ROOT = Path("data/ft_compare")
TRAIN = Path("data/retrain_v7/full/train_aug2.jsonl")
OUT = Path("../../evidence/ft-compare-v7b/diagnosis/gaps")
PATHS = {
    "base_gpu": ROOT / "run_v7b/base/all_pdf/predictions.jsonl",
    "base_cpu_v4": ROOT / "diag_v7b/base_v4prompt_cpu/all_pdf/predictions.jsonl",
    "base_cpu_v7": ROOT / "diag_v7b/base_v7prompt/all_pdf/predictions.jsonl",
    "v7aug2": ROOT / "run_v7b/v7aug2/all_pdf/predictions.jsonl",
}
ORIGINAL = {
    **{f"personal_info.{x}": f"{x} Acc" for x in ("full_name", "email", "phone", "github_url")},
    **{x: f"{x} F1" for x in ("education.school", "experience.company", "experience.job_title",
                                 "personal_projects.name", "skills", "skills_canonical",
                                 "certificates", "honours", "languages")},
}
EXTRA = tuple(f"{section}.{key}" for section, keys in ITEM_KEYS.items()
              for key in keys if f"{section}.{key}" not in ORIGINAL
              and section != "languages") + ("languages.note", "objective.content")
SEED = 20261130
ROUNDS = 2000


def field_values(profile, field):
    p = normalize_profile(profile)
    if field == "objective.content":
        return [p["objective"]] if p["objective"] else []
    section, key = field.split(".", 1)
    if section == "personal_info":
        return [p[section][key]] if p[section].get(key) else []
    result = []
    for item in p[section]:
        value = item.get(key)
        result.extend(value if isinstance(value, list) else [value])
    return [str(x) for x in result if x is not None and normalize(str(x))]


def extra_score(pred, gold, field):
    return _match_set(field_values(pred, field), field_values(gold, field))


def f1(counts):
    tp, fp, fn = (sum(c[k] for c in counts) for k in ("tp", "fp", "fn"))
    # Match aggregate(): no precision or recall means unavailable.
    return 2 * tp / (2 * tp + fp + fn) if tp + fp and tp + fn else None


def extra_bootstrap(a, b, rounds=ROUNDS, seed=SEED):
    rng = random.Random(seed)
    diffs = []
    for _ in range(rounds):
        ids = [rng.randrange(len(a)) for _ in a]
        x, y = f1([a[i] for i in ids]), f1([b[i] for i in ids])
        if x is not None and y is not None:
            diffs.append(y - x)
    diffs.sort()
    return ([diffs[int(.025 * (len(diffs) - 1))], diffs[int(.975 * (len(diffs) - 1))]]
            if diffs else None)


def features(text, gold):
    """Explicit measurable proxies, not inferred visual layout."""
    p = normalize_profile(gold)
    norm = normalize(text)
    return {
        "github_text": bool(re.search(r"github\.com", text, re.I)),
        "multi_school": len([x for x in p["education"] if x.get("school")]) >= 2,
        "multi_company": len([x for x in p["experience"] if x.get("company")]) >= 2,
        "multi_project": len([x for x in p["personal_projects"] if x.get("name")]) >= 2,
        "technical_languages_heading": bool(re.search(r"technical skills", text, re.I)
                                            and re.search(r"\blanguages\b", text, re.I)),
        "vietnamese_text": bool(re.search(r"[ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]", text, re.I)),
        "english_headings": any(x in norm for x in ("education", "experience", "projects")),
        "gpa_text": bool(re.search(r"\bgpa\b", text, re.I)),
        "date_range_text": bool(re.search(r"\b(?:19|20)\d{2}\s*[-–—/]\s*(?:(?:19|20)\d{2}|present|nay)", text, re.I)),
    }


def feature_counts(rows):
    counts = Counter()
    real_docs = {}
    for row in rows:
        gold = row["output"]
        gold = json.loads(gold) if isinstance(gold, str) else gold
        fs = features(row["input"], gold)
        counts.update(k for k, v in fs.items() if v)
        if row.get("source") == "real":
            real_docs.setdefault(row.get("doc") or row["id"], set()).update(k for k, v in fs.items() if v)
    return {k: {"train_rows": counts[k], "real_unique_docs": sum(k in x for x in real_docs.values())}
            for k in features("", {})}


def fmt(x):
    return "–" if x is None else f"{x:.3f}".replace(".", ",")


def main():
    samples = load_split(ROOT / "gold_reviewed_unseen.jsonl")
    ids = [s.id for s in samples]
    cases = load_predictions(ROOT / "cases_34.jsonl")
    if len(ids) != 34 or len(set(ids)) != 34 or set(ids) != set(cases):
        raise ValueError("Invalid gold/case IDs")
    if any(s.cv_text != cases[s.id]["input"] for s in samples):
        raise ValueError("Gold/case text mismatch")
    pred = {}
    for model, path in PATHS.items():
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        pred[model] = {r["id"]: r for r in rows}
        if len(rows) != 34 or set(pred[model]) != set(ids) or any(r.get("status") != 200 for r in rows):
            raise ValueError(f"Incomplete or failed predictions: {model}")
    train = [json.loads(x) for x in TRAIN.read_text().splitlines() if x.strip()]
    linker = getattr(get_kb(), "linker", None)
    result = {"n": 34, "seed": SEED, "rounds": ROUNDS, "variants": {},
              "train_coverage": feature_counts(train),
              "train_rows": len(train),
              "train_real_unique_docs": len({r.get("doc") or r["id"] for r in train if r.get("source") == "real"}),
              "sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in [*PATHS.values(), TRAIN, ROOT / "gold_reviewed_unseen.jsonl", ROOT / "cases_34.jsonl"]},
              "review_status": "heuristic_only_not_manually_reviewed"}
    for v in "AB":
        profiles = {m: [VARIANTS[v](deepcopy(pred[m][s.id]["data"]), s.cv_text) for s in samples] for m in pred}
        scores = {m: [score_sample(p, s.gold, s.cv_text, linker=linker)
                      for p, s in zip(profiles[m], samples)] for m in pred}
        vals = {m: values(scores[m]) for m in pred}
        cis = bootstrap(scores["base_gpu"], scores["v7aug2"], ROUNDS, SEED)
        extras = {m: {f: [extra_score(p, s.gold, f) for p, s in zip(profiles[m], samples)]
                      for f in EXTRA} for m in pred}
        block = {}
        for field in (*ORIGINAL, *EXTRA, "objective.presence"):
            if field in ORIGINAL:
                key = ORIGINAL[field]
                points = {m: vals[m].get(key) for m in pred}
                ci = cis.get(key)
                metric = "accuracy" if field.startswith("personal_info.") else "micro-F1"
            elif field == "objective.presence":
                points = {m: aggregate(scores[m])["objective_agreement"] for m in pred}
                a = [{"tp": int(x["objective"]["gold_present"] == x["objective"]["pred_present"]), "fp": 0, "fn": 0} for x in scores["base_gpu"]]
                b = [{"tp": int(x["objective"]["gold_present"] == x["objective"]["pred_present"]), "fp": 0, "fn": 0} for x in scores["v7aug2"]]
                rng = random.Random(SEED)
                diffs = sorted(sum(b[i]["tp"] - a[i]["tp"] for i in (rng.randrange(34) for _ in range(34))) / 34 for _ in range(ROUNDS))
                ci = [diffs[int(.025 * (ROUNDS - 1))], diffs[int(.975 * (ROUNDS - 1))]]
                metric = "presence agreement"
            else:
                points = {m: f1(extras[m][field]) for m in pred}
                ci = extra_bootstrap(extras["base_gpu"][field], extras["v7aug2"][field])
                metric = "normalized-set micro-F1 (fallback)"
            delta = None if points["base_gpu"] is None or points["v7aug2"] is None else points["v7aug2"] - points["base_gpu"]
            cpu = [abs(points[m] - points["base_gpu"]) for m in ("base_cpu_v4", "base_cpu_v7")
                   if points[m] is not None and points["base_gpu"] is not None]
            block[field] = {"metric": metric, "points": points, "delta": delta, "ci95": ci,
                            "within_cpu_range": abs(delta) <= max(cpu) if delta is not None and cpu else None}
        result["variants"][v] = block
    OUT.mkdir(parents=True, exist_ok=True)
    json_path, md_path = OUT / "gap_analysis.json", OUT / "gap_analysis.md"
    if json_path.exists() or md_path.exists():
        raise FileExistsError("Refusing to overwrite existing evidence")
    lines = ["# So sánh khoảng trống v7aug2", "",
             "**BẢN ĐỊNH LƯỢNG SƠ BỘ — chưa rà thủ công từng lỗi, chưa kết luận nguyên nhân hay đề xuất nhóm sinh.**", "",
             "34 CV, nhãn reviewed gốc; paired bootstrap theo CV 2.000 vòng, seed 20261130. A và B dùng VARIANTS hiện có.",
             "Dấu *: điểm v7aug2 thấp hơn base GPU. CPU gồm hai prompt v4/v7; dấu ≈ nghĩa là |Δ| không vượt giá trị lớn nhất của |CPU − GPU|, chỉ là độ dao động quan sát, không chứng minh nguyên nhân thiết bị.",
             "Các trường có metric gốc dùng accuracy/F1 của scorer. Trường còn lại dùng micro-F1 của tập giá trị normalize, gộp các mục theo CV, không ghép thực thể; khác biệt diễn đạt/mô tả có thể bị tính sai.",
             "Objective.presence chỉ đo đồng thuận có/rỗng; objective.content là fallback khớp nguyên văn sau normalize. Job title chỉ chấm trên cặp company khớp.",
             "Khoảng tin cậy bỏ vòng bootstrap không xác định F1/accuracy; không có điểm hoặc CI được ghi là –.", ""]
    for v, block in result["variants"].items():
        lines += [f"## Biến thể {v}", "", "| Trường (metric) | GPU | CPU v4 | CPU v7 | v7aug2 | Δ [CI95] |",
                  "|---|---:|---:|---:|---:|---|"]
        for field, e in block.items():
            p = e["points"]
            mark = (" *" if e["delta"] is not None and e["delta"] < 0 else "") + (" ≈" if e["within_cpu_range"] and e["delta"] is not None and e["delta"] < 0 else "")
            lo, hi = e["ci95"] or (None, None)
            lines.append(f"| {field} ({e['metric']}){mark} | {fmt(p['base_gpu'])} | {fmt(p['base_cpu_v4'])} | {fmt(p['base_cpu_v7'])} | {fmt(p['v7aug2'])} | {fmt(e['delta'])} [{fmt(lo)}; {fmt(hi)}] |")
        lines.append("")
    lines += ["## Độ phủ train theo proxy", "",
              f"{result['train_rows']} dòng; {result['train_real_unique_docs']} doc thật duy nhất theo source=real/doc. Các proxy là điều kiện máy xác định, không đại diện chắc chắn bố cục hiển thị.",
              "", "| Proxy | Dòng train | Doc thật |", "|---|---:|---:|"]
    for k, c in result["train_coverage"].items():
        lines.append(f"| {k} | {c['train_rows']} | {c['real_unique_docs']} |")
    lines += ["", "## Chưa hoàn tất", "",
              "- Chưa đọc rà từng lỗi/CV, phân loại và liên kết đặc điểm với lỗi; không suy diễn proxy là nguyên nhân.",
              "- Chưa đề xuất ngân sách CV tổng hợp: cần rà nhãn, bố cục nguồn và khả năng ghép/render trước.",
              "- Tham khảo `../error_analysis.md` cho phân tích company/languages đã rà; certificates/honours ở đó chỉ heuristic.",
              "- Tái chạy từ `ai-service/extraction`: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m eval.gap_analysis_v8`; script từ chối ghi đè artifacts.", ""]
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    md_path.write_text("\n".join(lines))


if __name__ == "__main__":
    main()
