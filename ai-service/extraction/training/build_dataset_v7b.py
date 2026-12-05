"""Append grounded v7b variants to an existing train_aug JSONL (train only)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import random

from training.augment_v7b import build
from training.train_v7 import load_jsonl

TOKENIZER = "unsloth/Qwen3-1.7B"
DEFAULT_DIR = Path("data/retrain_v7/full")
SEED = 20261205


def load_tokenizer(name):
    """Optional, local-cache-only; never download model files."""
    if name is None:
        return None
    try:
        from transformers import AutoTokenizer
        return AutoTokenizer.from_pretrained(name, local_files_only=True)
    except (ImportError, OSError, ValueError):
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, default=DEFAULT_DIR / "train.jsonl")
    parser.add_argument("--train-aug", type=Path, default=DEFAULT_DIR / "train_aug.jsonl")
    parser.add_argument("--out", type=Path, default=DEFAULT_DIR / "train_aug2.jsonl")
    parser.add_argument("--summary", type=Path, default=DEFAULT_DIR / "summary_aug2.json")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--max-len", type=int, default=6144)
    parser.add_argument("--target-new", type=int, default=160)
    tokenizers = parser.add_mutually_exclusive_group()
    tokenizers.add_argument("--tokenizer", nargs="?", const=TOKENIZER, default=TOKENIZER,
                            help="Local tokenizer (default: unsloth/Qwen3-1.7B); never download")
    tokenizers.add_argument("--no-tokenizer", action="store_const", const=None,
                            dest="tokenizer", help="Use character-based length estimates")
    args = parser.parse_args(argv)
    # Guard against accidentally overwriting an input or mixing output formats.
    paths = [path.resolve() for path in (args.train, args.train_aug, args.out, args.summary)]
    if paths[2] in paths[:2] or paths[3] in paths[:3]:
        parser.error("Output paths must be distinct from inputs and each other")
    rows, summary = build(
        load_jsonl(args.train), load_jsonl(args.train_aug), random.Random(args.seed),
        tokenizer=load_tokenizer(args.tokenizer), max_len=args.max_len,
        target_new=args.target_new,
    )
    summary["seed"] = args.seed
    for path in (args.out, args.summary):
        path.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                        encoding="utf-8")
    args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    main()
