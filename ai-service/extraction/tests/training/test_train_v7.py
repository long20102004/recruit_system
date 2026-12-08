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
        for name in ("train", "train_aug", "train_aug2", "dev", "test"):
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
    assert parsed.select_by == "loss"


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
@pytest.mark.parametrize("variant", ["train", "train_aug", "train_aug2"])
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


def test_f1_args():
    parsed = args("--select-by", "f1", "--variant", "train_aug2", "--no-eval")
    assert parsed.select_by == "f1" and parsed.variant == "train_aug2"
    with pytest.raises(SystemExit):
        args("--select-by", "invalid")


def test_candidates_include_best_epochs_final_without_duplicates(tmp_path):
    for step in (10, 20, 30, 35):
        (tmp_path / f"checkpoint-{step}").mkdir()
    best = str(tmp_path / "checkpoint-20")
    candidates = cli.checkpoint_candidates(tmp_path, best, cli.epoch_checkpoints(tmp_path, 15, 2))
    assert [Path(p).name for p in candidates] == [
        "checkpoint-20", "checkpoint-10", "checkpoint-30", "checkpoint-35",
    ]


@pytest.mark.parametrize("explicit", [False, True])
def test_loss_selection_keeps_legacy_model_without_generation(monkeypatch, explicit):
    parsed = args(*(["--select-by", "loss"] if explicit else []))
    model = object()
    trainer = SimpleNamespace(model=model, state=SimpleNamespace(best_model_checkpoint="best-loss"))
    monkeypatch.setattr(cli, "load_checkpoint_adapter", lambda *a: pytest.fail("loaded adapter"))
    monkeypatch.setattr(cli, "evaluate_model", lambda *a: pytest.fail("generated dev"))
    assert cli.select_trained_checkpoint(parsed, trainer, None, [], []) == "best-loss"
    assert trainer.model is model


@pytest.mark.parametrize("losses,expected", [([.1, .4, .3], 30), ([.1, .2, .3], 20)])
def test_f1_selection_and_loss_tie_break(tmp_path, monkeypatch, losses, expected):
    parsed = args("--select-by", "f1", "--no-eval")
    parsed.out = tmp_path
    checkpoints = tmp_path / "ckpt"
    for step in (10, 20, 30):
        (checkpoints / f"checkpoint-{step}").mkdir(parents=True)
    model = SimpleNamespace(checkpoint=None)
    trainer = SimpleNamespace(model=model, state=SimpleNamespace(
        best_model_checkpoint=str(checkpoints / "checkpoint-10"),
        log_history=[dict(step=step, eval_loss=loss) for step, loss in zip((10, 20, 30), losses)],
    ))
    loads, seen = [], []

    def load(model, checkpoint):
        model.checkpoint = Path(checkpoint).name
        loads.append(model.checkpoint)

    def generate(model, tokenizer, groups, out, batch):
        assert groups == [("dev", [row()])]
        seen.append(model.checkpoint)
        path = out / "eval_dev"
        path.mkdir(parents=True)
        # Last two candidates tie on real macro F1; first has invalid JSON.
        prediction = dict(id=row()["id"], status=200, data=row()["output"])
        if model.checkpoint == "checkpoint-10":
            prediction.update(status=500, data=None)
        (path / "predictions.jsonl").write_text(json.dumps(prediction) + "\n")

    monkeypatch.setattr(cli, "load_checkpoint_adapter", load)
    monkeypatch.setattr(cli, "evaluate_model", generate)
    selected = cli.select_trained_checkpoint(
        parsed, trainer, None, [row()], cli.epoch_checkpoints(checkpoints, 10, 3),
    )
    assert Path(selected).name == f"checkpoint-{expected}"
    assert loads == [*seen, f"checkpoint-{expected}"]
    report = json.loads((tmp_path / "checkpoint_selection.json").read_text())
    assert report["selected"] == selected
    assert len(report["candidates"]) == 3
    assert report["candidates"][0]["f1"] == 0
    assert report["candidates"][1]["f1"] == pytest.approx(1 / 8)


def test_dev_macro_matches_compare_values_and_handles_string_gold(tmp_path):
    from eval.compare_models import values
    from eval.metrics import score_sample

    sample = row()
    gold = sample["output"]
    sample["output"] = json.dumps(gold)
    path = tmp_path / "predictions.jsonl"
    path.write_text(json.dumps(dict(id=sample["id"], status=200, data=gold)) + "\n")
    expected = values([score_sample(gold, gold, sample["input"])])["F1 trung bình (macro)"]
    assert cli.dev_macro_f1([sample], path) == expected
    path.write_text("")
    with pytest.raises(cli.DataValidationError, match="ids do not match"):
        cli.dev_macro_f1([sample], path)


def test_f1_evaluates_loss_when_final_save_has_no_logged_eval(tmp_path, monkeypatch):
    import sys

    parsed = args("--select-by", "f1")
    parsed.out = tmp_path
    checkpoint = tmp_path / "ckpt/checkpoint-3"
    checkpoint.mkdir(parents=True)
    model = object()
    calls = []
    trainer = SimpleNamespace(
        model=model,
        state=SimpleNamespace(best_model_checkpoint=str(checkpoint), log_history=[]),
        evaluate=lambda: calls.append("loss") or {"eval_loss": .25},
    )
    monkeypatch.setitem(sys.modules, "unsloth", SimpleNamespace(
        FastLanguageModel=SimpleNamespace(for_training=lambda m: calls.append("training-mode")),
    ))
    monkeypatch.setattr(cli, "load_checkpoint_adapter", lambda *a: calls.append("load"))
    monkeypatch.setattr(cli, "evaluate_model", lambda *a: calls.append("generation"))
    monkeypatch.setattr(cli, "dev_macro_f1", lambda *a: .5)
    assert cli.select_trained_checkpoint(parsed, trainer, None, [row()], []) == str(checkpoint)
    assert calls == ["load", "training-mode", "loss", "generation", "load"]
    report = json.loads((tmp_path / "checkpoint_selection.json").read_text())
    assert report["candidates"][0]["eval_loss"] == .25


@pytest.mark.parametrize("selection,expected", [("loss", "checkpoint-10"), ("f1", "checkpoint-20")])
def test_run_exports_selected_adapter(tmp_path, monkeypatch, selection, expected):
    """Run orchestration without GPU libraries, using synthetic labels and adapters."""
    import sys

    parsed = args("--select-by", selection, "--no-eval")
    parsed.out = tmp_path
    events = []

    class Model:
        checkpoint = "checkpoint-10"  # Trainer restored its loss-best model.

        def save_pretrained(self, path):
            events.append(("adapter", self.checkpoint))

    class Tokenizer:
        def __call__(self, text, **kwargs):
            return SimpleNamespace(input_ids=[1])

        def decode(self, tokens):
            return "{"

        def save_pretrained(self, path):
            pass

    model, tokenizer = Model(), Tokenizer()

    class Trainer:
        def __init__(self, **kwargs):
            self.model = kwargs["model"]
            self.train_dataset = [{"labels": [1]}]
            ckpt_dir = tmp_path / "ckpt"
            for step in (10, 20):
                (ckpt_dir / f"checkpoint-{step}").mkdir(parents=True)
            self.state = SimpleNamespace(
                best_model_checkpoint=str(ckpt_dir / "checkpoint-10"),
                log_history=[dict(step=10, eval_loss=.1), dict(step=20, eval_loss=.2)],
            )

        def train(self, **kwargs):
            return SimpleNamespace(metrics={"train_runtime": 1})

        def evaluate(self):
            return {"eval_loss": .9}

    fast_model = SimpleNamespace(from_pretrained=lambda **k: (model, tokenizer),
                                 get_peft_model=lambda model, **k: model)
    monkeypatch.setitem(sys.modules, "unsloth", SimpleNamespace(FastLanguageModel=fast_model))
    monkeypatch.setitem(sys.modules, "unsloth.chat_templates",
                        SimpleNamespace(train_on_responses_only=lambda trainer, **k: trainer))
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=SimpleNamespace(
        is_available=lambda: True, is_bf16_supported=lambda: False,
        reset_peak_memory_stats=lambda: None, max_memory_allocated=lambda: 1,
        get_device_name=lambda index: "Synthetic GPU",
    )))
    monkeypatch.setitem(sys.modules, "datasets",
                        SimpleNamespace(Dataset=SimpleNamespace(from_list=lambda rows: rows)))
    monkeypatch.setitem(sys.modules, "trl",
                        SimpleNamespace(SFTConfig=lambda **k: k, SFTTrainer=Trainer))
    monkeypatch.setitem(sys.modules, "transformers.trainer_utils",
                        SimpleNamespace(get_last_checkpoint=lambda path: None))
    monkeypatch.setattr(cli, "load_data", lambda *a, **k: {
        "train": [row()], "dev": [row()], "test": [row()], "fixed": [row()],
    })

    def load(model, path):
        model.checkpoint = Path(path).name

    def generate(model, tokenizer, groups, out, batch):
        assert groups == [("dev", [row()])]
        events.append(("dev", model.checkpoint))

    monkeypatch.setattr(cli, "load_checkpoint_adapter", load)
    monkeypatch.setattr(cli, "evaluate_model", generate)
    monkeypatch.setattr(cli, "dev_macro_f1",
                        lambda rows, path: .8 if "checkpoint-20" in str(path) else .5)
    monkeypatch.setattr(cli, "export_gguf",
                        lambda model, tokenizer, out: events.append(("gguf", model.checkpoint)))
    cli.run(parsed)
    assert events[-2:] == [("adapter", expected), ("gguf", expected)]
    assert len([e for e in events if e[0] == "dev"]) == (2 if selection == "f1" else 0)


def test_load_checkpoint_adapter_replaces_default_weights_on_same_model(monkeypatch):
    import sys

    model, weights = object(), {"synthetic.lora": object()}
    calls = []
    monkeypatch.setitem(sys.modules, "peft.utils.save_and_load", SimpleNamespace(
        load_peft_weights=lambda path, device: calls.append((path, device)) or weights,
    ))
    monkeypatch.setitem(sys.modules, "peft", SimpleNamespace(
        set_peft_model_state_dict=lambda m, w, adapter_name: calls.append((m, w, adapter_name)),
    ))
    cli.load_checkpoint_adapter(model, "/synthetic/checkpoint-10")
    assert calls == [("/synthetic/checkpoint-10", "cpu"), (model, weights, "default")]
