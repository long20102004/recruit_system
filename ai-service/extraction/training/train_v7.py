"""GPU CLI equivalent of retrain_v7_colab.ipynb; helpers need no GPU packages."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import shutil
import sys
import time

from app.services.prompt import render_prompt, render_target

BASE_MODEL = "unsloth/Qwen3-1.7B"
MAX_NEW_TOKENS = 2048
TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
SPLITS = ("full", "fold0", "fold1", "fold2", "fold3", "fold4")


class DataValidationError(ValueError):
    """Only sanitized messages constructed here, safe to show in remote logs."""


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--split", choices=SPLITS, default="full")
    parser.add_argument("--variant", choices=("train", "train_aug", "train_aug2"), default="train")
    parser.add_argument("--select-by", choices=("loss", "f1"), default="loss",
                        help="Select by dev loss (legacy) or generated dev macro F1")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--max-len", type=int, default=6144)
    parser.add_argument("--eval-batch", type=int, default=4)
    parser.add_argument("--no-eval", action="store_true",
                        help="Skip generation/reports, not trainer dev loss or best-model selection")
    parser.add_argument("--no-gguf", action="store_true")
    parser.add_argument("--eval-fixed", action="store_true", default=True,
                        help="Also score fixed_test for folds (already enabled, as in notebook)")
    args = parser.parse_args(argv)
    if min(args.epochs, args.max_len, args.eval_batch) <= 0 or not (
        math.isfinite(args.lr) and args.lr > 0
    ):
        parser.error("epochs, lr, max-len and eval-batch must be positive")
    return args


def load_jsonl(path):
    """Read without including private row contents in validation errors."""
    rows = []
    with Path(path).open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, TypeError):
                raise DataValidationError(f"Invalid JSONL at line {number}") from None
            if not isinstance(row, dict):
                raise DataValidationError(f"Expected object at line {number}")
            rows.append(row)
    return rows


def full_text(row):
    gold = row["output"]
    gold = json.loads(gold) if isinstance(gold, str) else gold
    return render_prompt(row["input"]) + row.get("completion", render_target(gold))


def validate_rows(rows, name, *, require_prompt=True, require_completion=False,
                  tokenizer=None, max_len=6144):
    """Validate prompts and optionally full token lengths; never log CVs or IDs."""
    seen = set()
    for index, row in enumerate(rows):
        where = f"{name}: row {index + 1}"
        if not isinstance(row.get("id"), str) or not row["id"]:
            raise DataValidationError(f"{where}: missing id")
        if row["id"] in seen:
            raise DataValidationError(f"{name}: duplicate id")
        seen.add(row["id"])
        if not isinstance(row.get("input"), str):
            raise DataValidationError(f"{where}: missing input")
        if require_prompt and "prompt" not in row:
            raise DataValidationError(f"{where}: missing prompt")
        if "prompt" in row and row["prompt"] != render_prompt(row["input"]):
            raise DataValidationError(f"{where}: prompt mismatch")
        if require_completion and not isinstance(row.get("completion"), str):
            raise DataValidationError(f"{where}: missing completion")
        try:
            text = full_text(row)
        except (KeyError, TypeError, ValueError):
            raise DataValidationError(f"{where}: invalid output/completion") from None
        if tokenizer is not None:
            length = len(tokenizer(text, add_special_tokens=False).input_ids)
            if length > max_len:
                raise DataValidationError(f"{where}: token length exceeds max-len ({length} > {max_len})")


def load_data(data, split, variant, *, eval_fixed=True):
    data = Path(data)
    train = load_jsonl(data / split / f"{variant}.jsonl")
    dev = load_jsonl(data / split / "dev.jsonl")
    fixed = load_jsonl(data / "fixed_test/gold_reviewed_unseen.jsonl") if (
        split == "full" or eval_fixed
    ) else []
    test = fixed if split == "full" else load_jsonl(data / split / "test.jsonl")
    if not train or not dev or not test:
        raise DataValidationError("train, dev and test must be nonempty")
    if fixed and len(fixed) not in (34, 60):  # 34 = v7/v8 reviewed_unseen, 60 = v9 human test
        raise DataValidationError("fixed_test must contain 34 (v7/v8) or 60 (v9) rows")
    # Notebook also requires the builder's summary artifact.
    with (data / "summary.json").open(encoding="utf-8") as stream:
        json.load(stream)
    groups = {"train": train, "dev": dev, "test": test, "fixed": fixed}
    validate_data(groups, split)
    return groups


def validate_data(groups, split, *, tokenizer=None, max_len=6144):
    for name, rows in groups.items():
        validate_rows(
            rows, name, require_prompt=name != "fixed" and not (split == "full" and name == "test"),
            require_completion=name in ("train", "dev"),
            tokenizer=tokenizer if name in ("train", "dev") else None,  # test/fixed are inference-only
            max_len=max_len,
        )


def select_eval_groups(groups, split, *, eval_fixed=True, smoke=False):
    selected = [("fixed_test", groups["fixed"])] if split == "full" else [
        ("test", groups["test"])
    ]
    if split != "full" and eval_fixed:
        selected.append(("fixed_test", groups["fixed"]))
    return [(name, rows[:2] if smoke else rows) for name, rows in selected]


def build_trainer_config(args, *, bf16_supported):
    """SFTConfig kwargs, kept identical to the reviewed notebook."""
    return dict(
        dataset_text_field="text", packing=False, dataset_num_proc=2,
        per_device_train_batch_size=1, gradient_accumulation_steps=8,
        per_device_eval_batch_size=1, num_train_epochs=args.epochs,
        max_steps=10 if args.smoke else -1, learning_rate=args.lr,
        warmup_ratio=0.05, lr_scheduler_type="cosine", weight_decay=0.01, optim="adamw_8bit",
        fp16=not bf16_supported, bf16=bf16_supported, logging_steps=5,
        eval_strategy="steps", eval_steps=10, save_strategy="steps", save_steps=10,
        save_total_limit=None, load_best_model_at_end=True, metric_for_best_model="eval_loss",
        greater_is_better=False, output_dir=str(args.out / "ckpt"), report_to="none",
        seed=42, data_seed=42,
    )


def epoch_checkpoints(ckpt_dir, steps_per_epoch, epochs):
    ckpt_dir = Path(ckpt_dir)
    steps = sorted(int(p.name.removeprefix("checkpoint-")) for p in ckpt_dir.glob("checkpoint-*")
                   if p.is_dir() and p.name.removeprefix("checkpoint-").isdigit())
    result = []
    for epoch in range(1, epochs + 1):
        target = epoch * steps_per_epoch
        closest = min(steps, key=lambda step: (abs(step - target), step)) if steps else None
        result.append({"epoch": epoch, "target_step": target,
                       "checkpoint": str(ckpt_dir / f"checkpoint-{closest}") if closest is not None else None})
    return result


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def checkpoint_candidates(ckpt_dir, best_checkpoint, epoch_records):
    """Deduplicate loss-best, epoch-end approximations and the final saved checkpoint."""
    paths = sorted(
        (p for p in Path(ckpt_dir).glob("checkpoint-*")
         if p.is_dir() and p.name.removeprefix("checkpoint-").isdigit()),
        key=lambda p: int(p.name.removeprefix("checkpoint-")),
    )
    candidates = [best_checkpoint, *(r["checkpoint"] for r in epoch_records),
                  str(paths[-1]) if paths else None]
    return list(dict.fromkeys(str(Path(p).resolve()) for p in candidates if p))


def load_checkpoint_adapter(model, checkpoint):
    """Replace the active LoRA weights in place; do not allocate another GPU base model."""
    from peft import set_peft_model_state_dict
    from peft.utils.save_and_load import load_peft_weights

    weights = load_peft_weights(str(checkpoint), device="cpu")
    set_peft_model_state_dict(model, weights, adapter_name="default")


def dev_macro_f1(rows, prediction_path):
    from eval.compare_models import values
    from eval.metrics import score_sample

    records = load_jsonl(prediction_path)
    predictions = {record["id"]: record for record in records}
    if len(predictions) != len(records) or set(predictions) != {row["id"] for row in rows}:
        raise DataValidationError("dev: prediction ids do not match labels")
    scores = []
    for row in rows:
        record = predictions[row["id"]]
        gold = json.loads(row["output"]) if isinstance(row["output"], str) else row["output"]
        scores.append(score_sample(
            record.get("data") if record["status"] == 200 else None, gold, row["input"],
        ))
    # values calls eval.metrics.aggregate and excludes skills_canonical from this macro.
    return values(scores)["F1 trung bình (macro)"]


def select_trained_checkpoint(args, trainer, tokenizer, dev_rows, epoch_records):
    """Loss mode deliberately leaves Trainer's restored best model untouched."""
    if args.select_by == "loss":
        return trainer.state.best_model_checkpoint
    candidates = checkpoint_candidates(
        args.out / "ckpt", trainer.state.best_model_checkpoint, epoch_records,
    )
    if not candidates:
        raise RuntimeError("No saved checkpoints for F1 selection")
    losses = {int(r["step"]): r["eval_loss"] for r in trainer.state.log_history
              if "eval_loss" in r and "step" in r}
    results = []
    for checkpoint in candidates:
        load_checkpoint_adapter(trainer.model, checkpoint)
        step = int(Path(checkpoint).name.removeprefix("checkpoint-"))
        loss = losses.get(step)
        if loss is None:
            # Final saves need not coincide with the ten-step evaluation schedule.
            from unsloth import FastLanguageModel
            FastLanguageModel.for_training(trainer.model)
            loss = trainer.evaluate()["eval_loss"]
        if not math.isfinite(loss):
            raise RuntimeError("Non-finite checkpoint eval loss")
        out = args.out / "checkpoint_selection" / Path(checkpoint).name
        evaluate_model(trainer.model, tokenizer, [("dev", dev_rows)], out, args.eval_batch)
        f1 = dev_macro_f1(dev_rows, out / "eval_dev/predictions.jsonl")
        if not math.isfinite(f1):
            raise RuntimeError("Non-finite checkpoint F1")
        results.append(dict(checkpoint=checkpoint, eval_loss=loss, f1=f1))
    chosen = min(results, key=lambda r: (-r["f1"], r["eval_loss"]))
    load_checkpoint_adapter(trainer.model, chosen["checkpoint"])
    write_json(args.out / "checkpoint_selection.json",
               dict(select_by="f1", candidates=results, selected=chosen["checkpoint"]))
    return chosen["checkpoint"]


def prepend_step0_eval(log_history, metrics):
    """Include the pre-training evaluation, which Trainer does not retain after train()."""
    if metrics is None:
        return list(log_history)
    return [{"step": 0, "eval_loss": metrics.get("eval_loss"), "epoch": 0.0, **metrics},
            *log_history]


def prediction_ids(path):
    """Recover an interrupted final append, retaining every complete JSON record."""
    path = Path(path)
    if not path.exists():
        return set()
    done = set()
    with path.open("r+b") as stream:
        while True:
            start = stream.tell()
            line = stream.readline()
            if not line:
                break
            try:
                row = json.loads(line)
                done.add(row["id"])
            except (ValueError, KeyError, TypeError):
                if stream.read(1):
                    raise DataValidationError("Invalid prediction record before end of file") from None
                stream.truncate(start)
                break
            if not line.endswith(b"\n"):
                stream.seek(0, 2)
                stream.write(b"\n")
    return done


def evaluate_model(model, tokenizer, groups, out_dir, eval_batch):
    import torch
    from unsloth import FastLanguageModel
    from app.utils.json_parse import extract_json
    from eval.dataset import load_split_with_stats
    from eval.report import build_report

    FastLanguageModel.for_inference(model)
    tokenizer.padding_side = "left"
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    stop_id = tokenizer.convert_tokens_to_ids("<|im_end|>")
    if stop_id is None or stop_id == tokenizer.unk_token_id:
        raise ValueError("Invalid im_end token")
    for name, rows in groups:
        run_dir = out_dir / f"eval_{name}"
        run_dir.mkdir(parents=True, exist_ok=True)
        pred_path = run_dir / "predictions.jsonl"
        done = prediction_ids(pred_path)
        todo = sorted((row for row in rows if row["id"] not in done),
                      key=lambda row: len(render_prompt(row["input"])))
        with pred_path.open("a", encoding="utf-8") as stream:
            for index in range(0, len(todo), eval_batch):
                batch = todo[index:index + eval_batch]
                enc = tokenizer([render_prompt(row["input"]) for row in batch], return_tensors="pt",
                                padding=True, add_special_tokens=False).to("cuda")
                start = time.time()
                with torch.no_grad():
                    output = model.generate(
                        **enc, max_new_tokens=MAX_NEW_TOKENS, do_sample=False, use_cache=True,
                        eos_token_id=stop_id, pad_token_id=tokenizer.pad_token_id,
                    )
                elapsed = time.time() - start
                for row, seq in zip(batch, output[:, enc.input_ids.shape[1]:].tolist()):
                    n_out = next((k for k, token in enumerate(seq) if token == stop_id), len(seq))
                    text = tokenizer.decode(seq[:n_out], skip_special_tokens=True).strip()
                    try:
                        data, status = extract_json(text), 200
                    except Exception:
                        data, status = None, 500
                    record = dict(id=row["id"], status=status, latency_s=round(elapsed / len(batch), 3),
                                  output_tokens=n_out, hit_cap=n_out >= MAX_NEW_TOKENS, data=data)
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                stream.flush()
                print(name, min(index + eval_batch, len(todo)), "/", len(todo), flush=True)
        gold_path = run_dir / f"{name}.jsonl"
        with gold_path.open("w", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        samples, skipped = load_split_with_stats(gold_path)
        if skipped or len(samples) != len(rows):
            raise DataValidationError(f"{name}: invalid gold labels")
        build_report(str(run_dir), [str(gold_path)], variants=("A", "B", "C"))


def export_gguf(model, tokenizer, out_dir):
    out_dir = Path(out_dir)
    model.save_pretrained_gguf(str(out_dir), tokenizer, quantization_method="q4_k_m")
    sibling_dir = Path(str(out_dir) + "_gguf")
    files = sorted(
        path for root in (out_dir, sibling_dir) if root.exists()
        for path in root.rglob("*.gguf")
        if "q4_k_m" in path.name.lower()
    )
    if not files:
        raise RuntimeError("No Q4_K_M GGUF exported in output or sibling _gguf directory")
    target = out_dir / "model-v7-q4_k_m.gguf"
    source = files[0]
    if source.resolve() != target.resolve():
        shutil.move(str(source), str(target))
    if sibling_dir.exists() and not any(sibling_dir.iterdir()):
        sibling_dir.rmdir()
    for pattern in (
        "*.safetensors", "config.json", "generation_config.json",
        "tokenizer*", "special_tokens_map.json", "vocab.json", "merges.txt",
    ):
        for path in out_dir.glob(pattern):
            if path.is_file():
                path.unlink()
    checksums = []
    sha = hashlib.sha256()
    with target.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            sha.update(chunk)
    checksums.append(f"{sha.hexdigest()}  {target.relative_to(out_dir)}\n")
    (out_dir / "SHA256SUMS").write_text("".join(checksums), encoding="utf-8")


def run(args):
    print("Validating v7 data", flush=True)
    groups = load_data(args.data, args.split, args.variant, eval_fixed=args.eval_fixed)
    # Unsloth must precede transformers/TRL, and is deliberately not a module-level import.
    from unsloth import FastLanguageModel
    from unsloth.chat_templates import train_on_responses_only
    import torch
    from datasets import Dataset
    from trl import SFTConfig, SFTTrainer
    from transformers.trainer_utils import get_last_checkpoint

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required")
    args.out.mkdir(parents=True, exist_ok=True)
    print("Loading base model and LoRA", flush=True)
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=BASE_MODEL, max_seq_length=args.max_len, dtype=None, load_in_4bit=True)
    model = FastLanguageModel.get_peft_model(
        model, r=16, lora_alpha=32, lora_dropout=0, bias="none", target_modules=TARGET_MODULES,
        use_gradient_checkpointing="unsloth", random_state=42,
    )
    # Validate ALL rows before smoke truncation, matching the notebook.
    validate_data(groups, args.split, tokenizer=tokenizer, max_len=args.max_len)
    train_rows = groups["train"][:40] if args.smoke else groups["train"]
    dev_rows = groups["dev"][:6] if args.smoke else groups["dev"]
    train_ds, dev_ds = [Dataset.from_list([{"text": r["prompt"] + r["completion"]} for r in rows])
                        for rows in (train_rows, dev_rows)]
    cfg = build_trainer_config(args, bf16_supported=torch.cuda.is_bf16_supported())
    try:
        sft_args = SFTConfig(max_length=args.max_len, **cfg)
    except TypeError:
        sft_args = SFTConfig(max_seq_length=args.max_len, **cfg)
    trainer_kwargs = dict(model=model, train_dataset=train_ds, eval_dataset=dev_ds, args=sft_args)
    try:
        trainer = SFTTrainer(processing_class=tokenizer, **trainer_kwargs)
    except TypeError:
        trainer = SFTTrainer(tokenizer=tokenizer, **trainer_kwargs)
    trainer = train_on_responses_only(
        trainer, instruction_part="<|im_start|>user\n",
        response_part="<|im_start|>assistant\n<think>\n\n</think>\n\n",
    )
    labels = trainer.train_dataset[0]["labels"]
    decoded = tokenizer.decode([token for token in labels if token != -100])
    if not decoded.lstrip().startswith("{") or "<|im_start|>" in decoded:
        raise ValueError("Invalid response-only loss mask")
    ckpt_dir = args.out / "ckpt"
    last_ckpt = get_last_checkpoint(str(ckpt_dir)) if ckpt_dir.is_dir() else None
    step0_eval = None
    if last_ckpt:
        step0_path = args.out / "step0_eval.json"
        if step0_path.exists():
            step0_eval = json.loads(step0_path.read_text(encoding="utf-8"))
    else:
        print("Evaluating dev loss at step 0", flush=True)
        step0_eval = trainer.evaluate()
        write_json(args.out / "step0_eval.json", step0_eval)
    print("Resuming training" if last_ckpt else "Starting training", flush=True)
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    stats = trainer.train(resume_from_checkpoint=last_ckpt)
    elapsed = time.monotonic() - start
    model = trainer.model
    steps_per_epoch = math.ceil(len(train_ds) / 8)
    epoch_records = epoch_checkpoints(ckpt_dir, steps_per_epoch, args.epochs)
    selected_checkpoint = select_trained_checkpoint(
        args, trainer, tokenizer, groups["dev"], epoch_records,
    )
    adapter_dir = args.out / "lora_adapter"
    model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    write_json(args.out / "train_log.json",
               prepend_step0_eval(trainer.state.log_history, step0_eval))
    versions = {}
    for package in ("torch", "transformers", "trl", "unsloth"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    env = dict(
        steps_per_epoch=steps_per_epoch,
        epoch_checkpoints=epoch_records,
        versions=versions, gpu=torch.cuda.get_device_name(0),
        peak_vram_bytes=torch.cuda.max_memory_allocated(), train_seconds_this_session=elapsed,
        train_runtime_reported=stats.metrics.get("train_runtime"), resumed_from=last_ckpt,
        best_checkpoint=trainer.state.best_model_checkpoint,
        selected_checkpoint=selected_checkpoint,
        step0_eval=step0_eval,
    )
    write_json(args.out / "env.json", env)
    if not args.no_eval:
        print("Predictions resume by id; use a new --out for a different model.", flush=True)
        print("Generating predictions and A/B/C reports", flush=True)
        evaluate_model(model, tokenizer, select_eval_groups(
            groups, args.split, eval_fixed=args.eval_fixed, smoke=args.smoke,
        ), args.out, args.eval_batch)
    if args.split == "full" and not args.no_gguf:
        print("Exporting GGUF q4_k_m and SHA256SUMS", flush=True)
        export_gguf(model, tokenizer, args.out / "gguf")


def main(argv=None):
    args = parse_args(argv)
    try:
        run(args)
    except DataValidationError as exc:
        print(f"train_v7: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        # Third-party exceptions can embed CV text: never print their payload/traceback.
        print(f"train_v7 failed ({type(exc).__name__}); check data, dependencies and GPU.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
