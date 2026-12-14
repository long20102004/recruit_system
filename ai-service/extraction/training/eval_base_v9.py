"""Chấm model gốc (không LoRA) trên test v9 với cùng prompt/giải mã/harness như model fine-tune.

    PYTHONPATH=. python training/eval_base_v9.py --data /root/v9/retrain_v9 --out /root/v9/runs/base_v9
"""
import argparse
import json
from pathlib import Path

from training.train_v7 import BASE_MODEL, evaluate_model, load_jsonl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--max-len", type=int, default=6144)
    ap.add_argument("--eval-batch", type=int, default=4)
    args = ap.parse_args()
    from unsloth import FastLanguageModel
    rows = load_jsonl(args.data / "fixed_test/gold_reviewed_unseen.jsonl")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=BASE_MODEL, max_seq_length=args.max_len, dtype=None, load_in_4bit=True)
    args.out.mkdir(parents=True, exist_ok=True)
    evaluate_model(model, tokenizer, [("fixed_test", rows)], args.out, args.eval_batch)
    print("done", len(rows))


if __name__ == "__main__":
    main()
