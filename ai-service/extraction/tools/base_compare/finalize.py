"""Local: raw.jsonl -> predictions.jsonl (eval.run_models format). Run from ai-service/extraction:
python -m tools.base_compare.finalize RAW_DIR OUT_DIR"""
import json, sys
from pathlib import Path
from app.utils.json_parse import extract_json

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
for raw in sorted(src.glob("*/raw.jsonl")):
    key = raw.parent.name; out = dst / key / "test50"; out.mkdir(parents=True, exist_ok=True)
    n = ok = 0
    with open(out / "predictions.jsonl", "w", encoding="utf-8") as f:
        for l in raw.open(encoding="utf-8"):
            r = json.loads(l); n += 1
            try:
                data = extract_json(r.get("text", "")) if r.get("text") else None
            except ValueError:
                data = None
            status = 200 if isinstance(data, dict) else 502
            ok += status == 200
            f.write(json.dumps({"id": r["id"], "status": status, "latency_s": r["latency_s"],
                                "output_tokens": r.get("output_tokens"), "prompt_tokens": r.get("prompt_tokens"),
                                "truncated": r.get("finish") if r.get("finish") != "stop" else None,
                                "data": data if status == 200 else None}, ensure_ascii=False) + "\n")
    print(key, n, "rows", ok, "json_ok")
