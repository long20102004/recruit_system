"""Score base and v8 (LoRA) on test50 on a GPU with the same HF/Unsloth generator (spec 016).

    python -m eval.eval_v8_gpu --gold data/retrain_v8/test50/gold.jsonl \
        --adapter /root/v8/runs/v8_full/lora_adapter --out /root/v8/eval [--models base v8]

Both models use the v7 prompt, greedy decoding and the same batch size, via
training.train_v7.evaluate_model. Writes <out>/<model>/eval_test50/{predictions.jsonl,report.*}.
Predictions are resumable by id; re-score locally with eval.diagnose_v7b after labels change.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    for row in rows:
        if not {"id", "input", "output"} <= row.keys():
            raise ValueError("gold rows need id, input and output")
    return rows


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gold", type=Path, required=True)
    ap.add_argument("--adapter", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--models", nargs="+", choices=("base", "v8"), default=["base", "v8"])
    ap.add_argument("--eval-batch", type=int, default=4)
    ap.add_argument("--max-len", type=int, default=12288)
    args = ap.parse_args(argv)

    from unsloth import FastLanguageModel  # import before transformers
    from peft import PeftModel

    from training.train_v7 import BASE_MODEL, evaluate_model

    rows = load_rows(args.gold)
    for name in args.models:
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=BASE_MODEL, max_seq_length=args.max_len, dtype=None, load_in_4bit=True)
        if name == "v8":
            model = PeftModel.from_pretrained(model, str(args.adapter))
        evaluate_model(model, tokenizer, [("test50", rows)], args.out / name, args.eval_batch)
        del model
        import gc

        import torch

        gc.collect()
        torch.cuda.empty_cache()
        print("done", name, flush=True)


if __name__ == "__main__":
    main()
