"""Per-field comparison of base vs v8 over EVERY leaf of the CV schema (spec 016).

    python -m eval.field_compare_v8 --gold data/retrain_v8/test50/gold.jsonl \
        --pred base=data/ft_compare/run_v8/gguf/base/test50/predictions.jsonl \
        --pred v8=data/ft_compare/run_v8/gguf/v8/test50/predictions.jsonl --out <dir>

Metric per field: micro F1 over the multiset of normalised values of that field across all items
of the CV (scalars count as one item). Normalisation: Unicode NFC, casefold, collapse whitespace,
strip surrounding punctuation. Long text fields (objective, description bullets) use the same exact
match after normalisation, so they are strict. CI95: paired bootstrap over CVs (2000 rounds).
Writes field_compare.md / .json. No CV content is written.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path

from eval.compare_models import load_predictions
from eval.dataset import load_split
from eval.variants import VARIANTS

FIELDS = [
    ("personal_info.full_name", None, "full_name"), ("personal_info.email", None, "email"),
    ("personal_info.phone", None, "phone"), ("personal_info.github_url", None, "github_url"),
    ("objective", None, None),
    ("education.school", "education", "school"), ("education.major", "education", "major"),
    ("education.start_year", "education", "start_year"), ("education.end_year", "education", "end_year"),
    ("education.gpa", "education", "gpa"),
    ("experience.company", "experience", "company"), ("experience.job_title", "experience", "job_title"),
    ("experience.start_date", "experience", "start_date"), ("experience.end_date", "experience", "end_date"),
    ("experience.description", "experience", "description"),
    ("personal_projects.name", "personal_projects", "name"), ("personal_projects.role", "personal_projects", "role"),
    ("personal_projects.team_size", "personal_projects", "team_size"),
    ("personal_projects.start_date", "personal_projects", "start_date"),
    ("personal_projects.end_date", "personal_projects", "end_date"),
    ("personal_projects.github_url", "personal_projects", "github_url"),
    ("personal_projects.description", "personal_projects", "description"),
    ("personal_projects.tech_stack", "personal_projects", "tech_stack"),
    ("skills", None, None), ("certificates", None, None), ("honours", None, None),
    ("languages.language", "languages", "language"), ("languages.note", "languages", "note"),
]


def norm(value) -> str | None:
    if value is None:
        return None
    text = unicodedata.normalize("NFC", str(value)).casefold()
    text = re.sub(r"\s+", " ", text).strip().strip(".,;:-•*·").strip()
    return text or None


def values(profile: dict | None, path: str, section: str | None, key: str | None) -> Counter:
    out: Counter = Counter()
    if not isinstance(profile, dict):
        return out

    def add(v):
        if isinstance(v, list):
            for x in v:
                add(x)
        elif (n := norm(v)) is not None:
            out[n] += 1

    if path.startswith("personal_info."):
        add((profile.get("personal_info") or {}).get(key))
    elif section is None:
        add(profile.get(path))
    else:
        for item in profile.get(section) or []:
            if isinstance(item, dict):
                add(item.get(key))
    return out


def counts(pred: Counter, gold: Counter) -> tuple[int, int, int]:
    tp = sum((pred & gold).values())
    return tp, sum(pred.values()) - tp, sum(gold.values()) - tp


def f1(rows: list[tuple[int, int, int]]) -> float | None:
    tp = sum(r[0] for r in rows); fp = sum(r[1] for r in rows); fn = sum(r[2] for r in rows)
    if tp + fp + fn == 0:
        return None
    return 2 * tp / (2 * tp + fp + fn)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gold", type=Path, required=True)
    ap.add_argument("--pred", action="append", required=True, metavar="NAME=PATH")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--rounds", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261130)
    args = ap.parse_args(argv)
    samples = load_split(args.gold)
    preds = {n: load_predictions(Path(p)) for n, p in (s.split("=", 1) for s in args.pred)}
    names = list(preds)
    a, b = names[0], names[1]
    result = {"n": len(samples), "metric": "micro F1 over normalised values", "variants": {}}
    md = [f"# So sánh từng trường: {b} vs {a} ({len(samples)} CV)", "",
          "Micro F1 trên tập giá trị đã chuẩn hoá (NFC, chữ thường, gộp khoảng trắng) của từng trường;",
          "trường văn bản dài (objective, description) khớp nguyên câu nên rất khắt khe.",
          f"CI95: bootstrap ghép cặp theo CV, {args.rounds} vòng. **In đậm** khi CI không chứa 0. n_gold = số giá trị trong nhãn.", ""]
    for variant in ("A", "B"):
        per = {}
        for field, section, key in FIELDS:
            rows = {n: [] for n in names}
            n_gold = 0
            for s in samples:
                g = values(s.gold, field, section, key)
                n_gold += sum(g.values())
                for n in names:
                    rec = preds[n].get(s.id)
                    data = rec.get("data") if rec and rec.get("status") == 200 else None
                    p = VARIANTS[variant](data, s.cv_text) if data is not None else None
                    rows[n].append(counts(values(p, field, section, key), g))
            vals = {n: f1(rows[n]) for n in names}
            rng = random.Random(args.seed)
            diffs = []
            idx = list(range(len(samples)))
            for _ in range(args.rounds):
                pick = [rng.choice(idx) for _ in idx]
                fa = f1([rows[a][i] for i in pick]); fb = f1([rows[b][i] for i in pick])
                if fa is not None and fb is not None:
                    diffs.append(fb - fa)
            diffs.sort()
            ci = (diffs[int(0.025 * len(diffs))], diffs[int(0.975 * len(diffs)) - 1]) if diffs else None
            per[field] = {"n_gold": n_gold, **{n: vals[n] for n in names},
                          "diff": None if None in (vals[a], vals[b]) else vals[b] - vals[a], "ci95": ci}
        result["variants"][variant] = per
        md += [f"## Biến thể {variant} ({'đầu ra trực tiếp' if variant == 'A' else 'sau hậu kiểm'})", "",
               f"| Trường | n_gold | {a} | {b} | {b} − {a} [CI95] |", "|---|---:|---:|---:|---|"]
        fmt = lambda x: "-" if x is None else f"{x:.3f}".replace(".", ",")
        for field, e in per.items():
            cell = f"{fmt(e['diff'])} [{fmt(e['ci95'][0]) if e['ci95'] else '-'}; {fmt(e['ci95'][1]) if e['ci95'] else '-'}]"
            if e["ci95"] and (e["ci95"][0] > 0 or e["ci95"][1] < 0):
                cell = f"**{cell}**"
            md.append(f"| {field} | {e['n_gold']} | {fmt(e[a])} | {fmt(e[b])} | {cell} |")
        md.append("")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "field_compare.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.out / "field_compare.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
