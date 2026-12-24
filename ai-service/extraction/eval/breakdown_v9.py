"""Tách mức tăng F1 của v9 theo nguyên nhân, từ dự đoán đã lưu trên test 60 CV; không chạy mô hình.

    cd ai-service/extraction && .venv/bin/python -m eval.breakdown_v9
"""
import collections
import json
from pathlib import Path

from app.postprocess.cleanup import is_junk_skill
from app.postprocess.schema import normalize_profile
from app.postprocess.text_match import normalize
from eval.compare_models import load_predictions, values
from eval.dataset import load_split
from eval.metrics import score_sample
from eval.variants import VARIANTS

DATA = Path(__file__).resolve().parents[1] / "data/retrain_v9"
RUN = DATA / "run_v9_full_train"
MACRO = "F1 trung bình (macro)"
FIELDS = ("experience.company", "experience.job_title", "education.school", "personal_projects.name",
          "skills", "certificates", "honours", "languages")


def main() -> None:
    samples = load_split(DATA / "test.jsonl")
    preds = {"base": load_predictions(RUN / "base_v9/eval_fixed_test/predictions.jsonl"),
             "v9": load_predictions(RUN / "eval_fixed_test/predictions.jsonl")}
    strata = json.loads((DATA / "split.json").read_text(encoding="utf-8"))["strata"]
    lang = {s.id: strata[s.id.replace("v9-", "")].split("/")[0] for s in samples}

    def score(model, variant, ids):
        out = []
        for s in samples:
            if s.id in ids:
                rec = preds[model][s.id]
                pred = VARIANTS[variant](rec.get("data"), s.cv_text) if rec["status"] == 200 else None
                out.append(score_sample(pred, s.gold, s.cv_text))
        v = values(out)
        rest = [v[f"{f} F1"] for f in FIELDS if f != "honours" and v[f"{f} F1"] is not None]
        return v[MACRO], sum(rest) / len(rest)

    everyone = {s.id for s in samples}
    groups = {"tất cả": everyone,
              "mô hình nền có JSON hợp lệ": {i for i in everyone if preds["base"][i]["status"] == 200},
              "tiếng Việt": {i for i in everyone if lang[i] == "vi"},
              "tiếng Anh": {i for i in everyone if lang[i] == "en"}}
    print("A = trước hậu kiểm, B = sau; 7 trường = bỏ giải thưởng")
    for name, ids in groups.items():
        for variant in "AB":
            b, t = score("base", variant, ids), score("v9", variant, ids)
            print(f"{name} (n={len(ids)}) {variant}: macro {b[0]:.3f} -> {t[0]:.3f}; 7 trường {b[1]:.3f} -> {t[1]:.3f}")

    lost = collections.Counter()
    for s in samples:
        data = preds["v9"][s.id].get("data")
        before, after = (normalize_profile(VARIANTS[v](data, s.cv_text))["skills"] for v in "AB")
        kept, gold = {normalize(x) for x in after}, {normalize(x) for x in s.gold["skills"]}
        for item in {normalize(x): x for x in before}.values():
            if normalize(item) in gold and normalize(item) not in kept:
                lost["luật bỏ kỹ năng > 8 từ hoặc không có chữ cái" if is_junk_skill(item) else "bước làm sạch/tách kỹ năng"] += 1
    print("Kỹ năng đúng bị mất sau hậu kiểm (v9):", dict(lost))


if __name__ == "__main__":
    main()
