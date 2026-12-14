"""Xuất evidence/ft-compare-v9/chart_data.json: thống kê dữ liệu và đường huấn luyện v9; không chạy mô hình.

    cd ai-service/extraction && .venv/bin/python ../../docs/reports/figures/src/chart_data_v9.py
"""
import json, re, statistics as st, collections
from pathlib import Path
from transformers import AutoTokenizer
import sys; sys.path.insert(0, ".")
ROOT = Path.cwd(); D = ROOT / "data/retrain_v9"; RUN = D / "run_v9_full_train"; EV = ROOT.parents[1] / "evidence/ft-compare-v9"
tok = AutoTokenizer.from_pretrained("unsloth/Qwen3-1.7B", local_files_only=True)
from app.services import prompt as P
rd = lambda p: [json.loads(l) for l in open(p, encoding="utf-8")]
sets = {"train": rd(D / "train.jsonl"), "dev": rd(D / "dev.jsonl"), "test": rd(D / "test.jsonl")}
split = json.load(open(D / "split.json")); summ = json.load(open(D / "summary.json"))
recs = {r["new_name"][:3]: r for r in json.load(open(ROOT.parents[1] / "dataset/dataset_new/records.json"))}
ntok = lambda s: len(tok.encode(s, add_special_tokens=False))
FIELDS = ["experience", "education", "personal_projects", "skills", "certificates", "honours", "languages"]
out = {"counts": summ["counts"], "token": {}, "fields": {}, "comp": {}, "prompt_tokens": ntok(P.render_prompt(""))}
for name, rows in sets.items():
    full, cv, js, chars = [], [], [], []
    for r in rows:
        lab = json.loads(r["output"]); pr = r.get("prompt") or P.render_prompt(r["input"]); co = r.get("completion") or P.render_target(lab)
        assert pr == P.render_prompt(r["input"])
        full.append(ntok(pr + co)); cv.append(ntok(r["input"])); js.append(ntok(r["output"])); chars.append(len(r["input"]))
    out["token"][name] = {"n": len(rows), "full": full, "cv": cv, "json": js, "chars_mean": st.mean(chars)}
    fs = {}
    for f in FIELDS:
        c = [len(json.loads(r["output"])[f]) for r in rows]
        fs[f] = {"mean": st.mean(c), "empty_frac": sum(x == 0 for x in c) / len(c)}
    out["fields"][name] = fs
    comp = collections.Counter()
    for r in rows:
        i = r["id"][3:]; rec = recs[i]; q = split["strata"][i].split("/")
        comp["src_" + ("cu" if rec["src"] == "all_pdf_cu" else "moi")] += 1; comp["lang_" + q[0]] += 1; comp["pages_" + q[1]] += 1; comp["fmt_" + q[2]] += 1
    out["comp"][name] = dict(comp)
log = json.load(open(RUN / "train_log.json")); sel = json.load(open(RUN / "checkpoint_selection.json")); step0 = json.load(open(RUN / "step0_eval.json"))
out["train_curve"] = [{"step": x["step"], "loss": x["loss"], "grad_norm": x.get("grad_norm")} for x in log if "loss" in x and "eval_loss" not in x]
out["eval_curve"] = [{"step": x["step"], "eval_loss": x["eval_loss"]} for x in log if "eval_loss" in x]
out["selection"] = sel; out["step0"] = step0; out["env"] = json.load(open(RUN / "env.json"))
EV.mkdir(parents=True, exist_ok=True); (EV / "chart_data.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
for n in sets:
    t = out["token"][n]; print(n, t["n"], "full tok sum", sum(t["full"]), "mean %.0f min %d max %d" % (st.mean(t["full"]), min(t["full"]), max(t["full"])), "| cv mean %.0f | json mean %.0f | chars %.0f" % (st.mean(t["cv"]), st.mean(t["json"]), t["chars_mean"]))
    print("  comp", out["comp"][n])
print("prompt tokens", out["prompt_tokens"]); print("env", {k: out["env"][k] for k in ("steps_per_epoch", "train_seconds_this_session", "peak_vram_bytes", "gpu") if k in out["env"]})
