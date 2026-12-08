"""Offline CLIs select legacy prompts locally and restore the serving prompt."""

import json
import sys
from types import SimpleNamespace

import pytest

from app.services import generator, model_loader, prompt
from eval import run_models, run_models_server
from training import legacy_prompt_v3


@pytest.mark.parametrize("cli", [run_models, run_models_server])
@pytest.mark.parametrize("version", ["v4", "v7"])
def test_eval_selects_prompt_without_environment_or_global_leak(
        monkeypatch, tmp_path, cli, version):
    split = tmp_path / "cases.jsonl"
    split.write_text(json.dumps({"id": "synthetic", "input": "Synthetic CV"}) + "\n")
    monkeypatch.setenv("PROMPT_VERSION", "ignored-sentinel")
    monkeypatch.setattr(model_loader, "state", model_loader.ModelState())
    monkeypatch.setitem(sys.modules, "llama_cpp", SimpleNamespace(Llama=lambda *a, **k: object()))
    monkeypatch.setattr(run_models_server, "ServerLlm", lambda *a, **k: object())
    original = generator.build_prompt
    captured = []

    def generate(text):
        captured.append(generator.build_prompt(text))
        return generator.GenerationResult('{"skills":["Python"]}', False, None, 5)

    monkeypatch.setattr(generator, "generate_cv_result", generate)
    args = (["--gguf", "synthetic.gguf"] if cli is run_models
            else ["--server", "http://unused.invalid"])
    with pytest.raises(SystemExit) as exit_info:
        cli.main(args + ["--prompt-version", version, "--split", f"test={split}",
                         "--out", str(tmp_path / "out")])
    assert exit_info.value.code == 0
    renderer = legacy_prompt_v3 if version == "v4" else prompt
    assert captured == [renderer.render_prompt("Synthetic CV")]
    assert generator.build_prompt is original
    import os
    assert os.environ["PROMPT_VERSION"] == "ignored-sentinel"
    result = json.loads((tmp_path / "out/test/predictions.jsonl").read_text())
    assert result["status"] == 200
