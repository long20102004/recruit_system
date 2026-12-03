"""Synthetic-only CPU tests: importing the CLI must not load GPU libraries."""

import builtins
import copy
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.prompt_v7 import render_prompt, render_target
from training import train_v7 as cli


def row(number=0, *, prompt=True):
    result = {"id": f"synthetic-{number}", "input": "Fictional CV for CPU testing",
              "output": {"skills": ["Python"]}}
    if prompt:
        result.update(prompt=render_prompt(result["input"]), completion=render_target(result["output"]))
    return result


@pytest.fixture
def data(tmp_path):
    root = tmp_path / "retrain_v7"
    for split in cli.SPLITS:
        (root / split).mkdir(parents=True)
        for name in ("train", "train_aug", "dev", "test"):
            rows = [row(i) for i in range(3)]
            (root / split / f"{name}.jsonl").write_text(
                "".join(json.dumps(item) + "\n" for item in rows), encoding="utf-8")
    (root / "fixed_test").mkdir()
    (root / "fixed_test/gold_reviewed_unseen.jsonl").write_text(
        "".join(json.dumps(row(i, prompt=False)) + "\n" for i in range(34)), encoding="utf-8")
    (root / "summary.json").write_text("{}", encoding="utf-8")
    return root


def args(*extra):
    return cli.parse_args(["--data", "/synthetic/data", "--out", "/synthetic/out", *extra])


def test_import_without_gpu_dependencies(monkeypatch):
    original = builtins.__import__

    def guarded(name, *positional, **kwargs):
        if name.split(".")[0] in {"unsloth", "trl", "torch", "transformers", "datasets"}:
            pytest.fail(f"GPU dependency imported: {name}")
        return original(name, *positional, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    importlib.reload(cli)
    cli.build_trainer_config(args(), bf16_supported=False)


def test_defaults():
    parsed = args()
    assert (parsed.split, parsed.variant) == ("full", "train")
    assert (parsed.epochs, parsed.lr, parsed.max_len, parsed.eval_batch) == (3, 2e-4, 6144, 4)
    assert parsed.data == Path("/synthetic/data")
    assert parsed.out == Path("/synthetic/out")
    assert parsed.eval_fixed  # Notebook's EVAL_FIXED=True, including folds.
    assert not any((parsed.smoke, parsed.no_eval, parsed.no_gguf))


def test_overrides():
    parsed = args("--split", "fold4", "--variant", "train_aug", "--smoke", "--epochs", "2",
                  "--lr", "0.001", "--max-len", "128", "--eval-batch", "2",
                  "--no-eval", "--no-gguf", "--eval-fixed")
    assert (parsed.split, parsed.variant) == ("fold4", "train_aug")
    assert (parsed.epochs, parsed.lr, parsed.max_len, parsed.eval_batch) == (2, .001, 128, 2)
    assert parsed.smoke and parsed.no_eval and parsed.no_gguf and parsed.eval_fixed


@pytest.mark.parametrize("extra", [
    ("--split", "fold5"), ("--variant", "bad"), ("--epochs", "0"), ("--lr", "-1"),
    ("--lr", "nan"), ("--lr", "inf"), ("--eval-batch", "0"), ("--max-len", "-1"),
])
def test_invalid_args(extra):
    with pytest.raises(SystemExit):
        args(*extra)


@pytest.mark.parametrize("bf16", [True, False])
def test_notebook_trainer_config(bf16):
    config = cli.build_trainer_config(args(), bf16_supported=bf16)
    assert config == {
        "dataset_text_field": "text", "packing": False, "dataset_num_proc": 2,
        "per_device_train_batch_size": 1, "gradient_accumulation_steps": 8,
        "per_device_eval_batch_size": 1, "num_train_epochs": 3, "max_steps": -1,
        "learning_rate": 2e-4, "warmup_ratio": .05, "lr_scheduler_type": "cosine",
        "weight_decay": .01, "optim": "adamw_8bit", "fp16": not bf16, "bf16": bf16,
        "logging_steps": 5, "eval_strategy": "steps", "eval_steps": 10,
        "save_strategy": "steps", "save_steps": 10, "save_total_limit": None,
        "load_best_model_at_end": True, "metric_for_best_model": "eval_loss",
        "greater_is_better": False, "output_dir": "/synthetic/out/ckpt",
        "report_to": "none", "seed": 42, "data_seed": 42,
    }
    assert len(cli.TARGET_MODULES) == 7
    assert cli.TARGET_MODULES == [
        "q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj",
    ]


def test_smoke_and_no_eval_preserve_dev_training():
    config = cli.build_trainer_config(args("--smoke", "--no-eval"), bf16_supported=False)
    assert config["max_steps"] == 10
    assert config["eval_steps"] == 10 and config["load_best_model_at_end"]


def test_prepend_step0_eval_to_training_log():
    history = [{"step": 10, "eval_loss": 0.4, "epoch": 1.0}]
    metrics = {"eval_loss": 0.8, "eval_runtime": 1.2, "eval_samples_per_second": 3.0}
    merged = cli.prepend_step0_eval(history, metrics)
    assert merged == [
        {"step": 0, "eval_loss": 0.8, "epoch": 0.0, **metrics},
        *history,
    ]
    assert cli.prepend_step0_eval(history, None) == history


@pytest.mark.parametrize("split", cli.SPLITS)
@pytest.mark.parametrize("variant", ["train", "train_aug"])
def test_load_and_eval_selection(data, split, variant):
    groups = cli.load_data(data, split, variant)
    before = copy.deepcopy(groups)
    selected = cli.select_eval_groups(groups, split)
    assert [name for name, _ in selected] == (
        ["fixed_test"] if split == "full" else ["test", "fixed_test"]
    )
    assert len(selected[-1][1]) == 34
    assert all(len(rows) == 2 for _, rows in cli.select_eval_groups(groups, split, smoke=True))
    assert groups == before
    if split == "full":
        assert groups["test"] is groups["fixed"]
    else:
        assert [name for name, _ in cli.select_eval_groups(groups, split, eval_fixed=False)] == ["test"]


def test_optional_fixed_not_required_for_fold(data):
    (data / "fixed_test/gold_reviewed_unseen.jsonl").unlink()
    groups = cli.load_data(data, "fold0", "train", eval_fixed=False)
    assert not groups["fixed"]


def test_fixed_count(data):
    (data / "fixed_test/gold_reviewed_unseen.jsonl").write_text(
        json.dumps(row(prompt=False)) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="exactly 34"):
        cli.load_data(data, "full", "train")


def test_empty_train(data):
    (data / "full/train.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="nonempty"):
        cli.load_data(data, "full", "train")


def test_wrong_prompt_private_error():
    sample = row()
    sample["id"] = "synthetic-private-id"
    sample["prompt"] = "synthetic-private-content"
    with pytest.raises(ValueError, match="prompt mismatch") as error:
        cli.validate_rows([sample], "train")
    assert "synthetic-private" not in str(error.value)


def test_wrong_fixed_prompt_also_rejected():
    sample = row()
    sample["prompt"] = "wrong"
    with pytest.raises(ValueError, match="prompt mismatch"):
        cli.validate_rows([sample], "fixed", require_prompt=False)


def test_missing_prompt_and_duplicate_id():
    with pytest.raises(ValueError, match="missing prompt"):
        cli.validate_rows([row(prompt=False)], "train")
    with pytest.raises(ValueError, match="duplicate id"):
        cli.validate_rows([row(), row()], "train")
    cli.validate_rows([row(prompt=False)], "fixed", require_prompt=False)


def test_token_validation_boundary_and_full_text():
    sample = row()
    sample["output"] = json.dumps(sample["output"])
    seen = []

    def tokenizer(text, *, add_special_tokens):
        seen.append(text)
        assert add_special_tokens is False
        return SimpleNamespace(input_ids=list(range(12)))

    cli.validate_rows([sample], "train", tokenizer=tokenizer, max_len=12)
    assert seen == [sample["prompt"] + sample["completion"]]
    with pytest.raises(ValueError, match="exceeds max-len"):
        cli.validate_rows([sample], "train", tokenizer=tokenizer, max_len=11)
    fixed = row(prompt=False)
    cli.validate_rows([fixed], "fixed", require_prompt=False, tokenizer=tokenizer)
    assert seen[-1] == render_prompt(fixed["input"]) + render_target(fixed["output"])


def test_invalid_jsonl_error_hides_contents(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('{"private-email": synthetic@example.test}', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1") as error:
        cli.load_jsonl(path)
    assert "synthetic@" not in str(error.value)


def test_epoch_checkpoint_tie_prefers_earlier(tmp_path):
    for step in (10, 20, 30):
        (tmp_path / f"checkpoint-{step}").mkdir()
    result = cli.epoch_checkpoints(tmp_path, 15, 2)
    assert result[0]["checkpoint"] == str(tmp_path / "checkpoint-10")
    assert result[1]["checkpoint"] == str(tmp_path / "checkpoint-30")
    assert cli.epoch_checkpoints(tmp_path / "absent", 15, 1)[0]["checkpoint"] is None


@pytest.mark.parametrize("tail", ['{"id":', '{"id":"synthetic-2"}', ''])
def test_prediction_resume_repairs_last_append(tmp_path, tail):
    path = tmp_path / "predictions.jsonl"
    path.write_text('{"id":"synthetic-1"}\n' + tail, encoding="utf-8")
    done = cli.prediction_ids(path)
    assert "synthetic-1" in done
    assert ("synthetic-2" in done) == ("synthetic-2" in tail)
    assert path.read_bytes().endswith(b"\n")
    assert {r["id"] for r in cli.load_jsonl(path)} == done


def test_prediction_resume_does_not_discard_middle_corruption(tmp_path):
    path = tmp_path / "predictions.jsonl"
    path.write_text('broken\n{"id":"synthetic-2"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="before end"):
        cli.prediction_ids(path)


def test_main_hides_third_party_exception(monkeypatch, capsys):
    def failed(_args):
        raise RuntimeError("synthetic-private-CV")

    monkeypatch.setattr(cli, "run", failed)
    assert cli.main(["--data", "fake", "--out", "fake"]) == 1
    captured = capsys.readouterr()
    assert "RuntimeError" in captured.err
    assert "synthetic-private-CV" not in captured.err + captured.out


def test_main_reports_safe_prompt_error(data, tmp_path, capsys):
    path = data / "full/train.jsonl"
    sample = row()
    sample["prompt"] = "synthetic-private-content"
    path.write_text(json.dumps(sample) + "\n", encoding="utf-8")
    assert cli.main(["--data", str(data), "--out", str(tmp_path / "out")]) == 1
    captured = capsys.readouterr()
    assert "prompt mismatch" in captured.err
    assert "synthetic-private" not in captured.err + captured.out


def test_gguf_checksum_without_gpu(tmp_path):
    class FakeModel:
        def save_pretrained_gguf(self, directory, tokenizer, quantization_method):
            assert quantization_method == "q4_k_m"
            sibling = Path(str(directory) + "_gguf")
            sibling.mkdir()
            (sibling / "Qwen3-1.7B.Q4_K_M.gguf").write_bytes(b"synthetic")

    target = tmp_path / "gguf"
    target.mkdir()
    (target / "merged.safetensors").write_bytes(b"merged")
    (target / "config.json").write_text("{}")
    (target / "tokenizer.json").write_text("{}")
    cli.export_gguf(FakeModel(), None, target)
    import hashlib
    gguf = target / "model-v7-q4_k_m.gguf"
    assert gguf.read_bytes() == b"synthetic"
    assert not list(target.glob("*.safetensors"))
    assert not (target / "config.json").exists()
    assert not (target / "tokenizer.json").exists()
    assert not Path(str(target) + "_gguf").exists()
    assert (target / "SHA256SUMS").read_text() == (
        f"{hashlib.sha256(b'synthetic').hexdigest()}  model-v7-q4_k_m.gguf\n"
    )


def test_gguf_requires_q4_k_m(tmp_path):
    class FakeModel:
        def save_pretrained_gguf(self, directory, tokenizer, quantization_method):
            sibling = Path(str(directory) + "_gguf")
            sibling.mkdir()
            (sibling / "model-f16.gguf").write_bytes(b"not-q4")

    with pytest.raises(RuntimeError, match="Q4_K_M"):
        cli.export_gguf(FakeModel(), None, tmp_path / "gguf")
