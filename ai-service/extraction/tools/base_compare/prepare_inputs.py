"""Local: build inputs.jsonl (id, system, user) from test50 cases with the production prompt.
Run from ai-service/extraction:  python -m tools.base_compare.prepare_inputs OUT.jsonl"""
import json, sys
from pathlib import Path
from app.services.prompt import SYSTEM_PROMPT
from app.utils.text import clean_cv_text

src = Path("data/retrain_v8/test50/cases.jsonl")
rows = [json.loads(l) for l in src.open(encoding="utf-8") if l.strip()]
with open(sys.argv[1], "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps({"id": r["id"], "system": SYSTEM_PROMPT, "user": clean_cv_text(r["input"]).strip()},
                           ensure_ascii=False) + "\n")
print(len(rows), "rows")
