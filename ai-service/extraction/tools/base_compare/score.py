"""Local: score all base-model predictions on test50. Run from ai-service/extraction:
python -m tools.base_compare.score data/base_compare  -> data/base_compare/summary.json + summary.md"""
import json, sys
from pathlib import Path
from eval.dataset import load_split
from eval.metrics import aggregate, score_sample
from eval.variants import VARIANTS, get_kb

root = Path(sys.argv[1])
samples = {s.id: s for s in load_split("data/retrain_v8/test50/gold.jsonl")}
linker = getattr(get_kb(), "linker", None)
out = {}
for pdir in sorted((root / "pred").iterdir()):
    key = pdir.name
    recs = {r["id"]: r for r in (json.loads(l) for l in (pdir / "test50" / "predictions.jsonl").open(encoding="utf-8"))}
    meta_p = root / "raw" / key / "meta.json"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    row = {"n": len(recs), "gguf_gb": round(meta.get("gguf_bytes", 0) / 1e9, 2), "vram_mib": meta.get("vram_peak_mib")}
    lat = sorted(r["latency_s"] for r in recs.values())
    toks = [r["output_tokens"] for r in recs.values() if r.get("output_tokens")]
    ptoks = [r["prompt_tokens"] for r in recs.values() if r.get("prompt_tokens")]
    row.update(latency_mean_s=round(sum(lat) / len(lat), 2), latency_p95_s=lat[min(len(lat) - 1, int(.95 * len(lat)))],
               out_tokens_mean=round(sum(toks) / len(toks)) if toks else None,
               prompt_tokens_mean=round(sum(ptoks) / len(ptoks)) if ptoks else None,
               json_ok=sum(r["status"] == 200 for r in recs.values()), cut_or_looped=sum(bool(r.get("truncated")) for r in recs.values()))
    for v in ("A", "B"):
        scores = []
        for sid, s in samples.items():
            r = recs.get(sid)
            pred = VARIANTS[v](r["data"], s.cv_text) if r and r["status"] == 200 else None
            scores.append(score_sample(pred, s.gold, s.cv_text, linker=linker))
        ag = aggregate(scores)
        f1s = {k: round(x["f1"], 3) for k, x in ag["fields"].items() if k != "languages" and x.get("f1") is not None}
        row[v] = {"macro_f1": round(sum(f1s.values()) / len(f1s), 3) if f1s else 0.0, "fields_f1": f1s,
                  "hallucination_rate": ag.get("hallucination_rate")}
    out[key] = row
(root / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
hdr = "| Mô hình | GGUF GB | VRAM MiB | JSON ok | Macro-F1 (A) | Macro-F1 (B) | Hallu (B) | Lat TB s | Tok vào | Tok ra |\n|---|---|---|---|---|---|---|---|---|---|\n"
rows = sorted(out.items(), key=lambda kv: -kv[1]["B"]["macro_f1"])
md = hdr + "".join(f"| {k} | {r['gguf_gb']} | {r['vram_mib']} | {r['json_ok']}/{r['n']} | {r['A']['macro_f1']} | {r['B']['macro_f1']} | {r['B']['hallucination_rate']} | {r['latency_mean_s']} | {r['prompt_tokens_mean']} | {r['out_tokens_mean']} |\n" for k, r in rows)
(root / "summary.md").write_text(md); print(md)
