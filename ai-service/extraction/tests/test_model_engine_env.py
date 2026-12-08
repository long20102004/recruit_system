"""GGUF-only startup, exact paths and .env precedence using a llama_cpp stub."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from app.core import config
from app.core import logging as service_logging
from app.services import model_fetch, model_loader


@pytest.mark.parametrize("flash, lookup", [(False, 0), (True, 4)])
def test_gguf_relative_path_and_speed_options(monkeypatch, tmp_path, flash, lookup):
    gguf = tmp_path / "model.gguf"
    gguf.touch()
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(config, "GGUF_MODEL_PATH", "model.gguf")
    monkeypatch.setattr(config, "LLAMA_FLASH_ATTN", flash)
    monkeypatch.setattr(config, "PROMPT_LOOKUP_TOKENS", lookup)
    monkeypatch.chdir(tmp_path.parent)
    monkeypatch.setattr(model_loader, "_preload_cuda_libs", lambda: None)
    calls = []
    monkeypatch.setitem(sys.modules, "llama_cpp", SimpleNamespace(
        Llama=lambda **kw: calls.append(kw) or object()))
    monkeypatch.setitem(sys.modules, "llama_cpp.llama_speculative", SimpleNamespace(
        LlamaPromptLookupDecoding=lambda num_pred_tokens: ("lookup", num_pred_tokens)))
    # Obsolete values must not affect startup, even invalid ones.
    for key in ("MODEL_ENGINE", "PROMPT_VERSION", "CV_MODEL_VERSION", "LORA_PATH"):
        monkeypatch.setenv(key, "invalid")
    monkeypatch.setattr(model_loader, "state", model_loader.ModelState())
    model_loader.load_model()
    assert calls[0]["model_path"] == str(gguf)
    assert model_loader.state.engine == "llama_cpp"
    assert model_loader.state.gguf_path_used == str(gguf)
    if lookup:
        assert calls[0]["flash_attn"] is True
        assert calls[0]["logits_all"] is True
        assert calls[0]["draft_model"] == ("lookup", 4)
    else:
        assert not {"flash_attn", "logits_all", "draft_model"} & calls[0].keys()


@pytest.mark.parametrize("failure", ["missing", "load", "download"])
def test_gguf_failure_leaves_model_unavailable(monkeypatch, tmp_path, failure):
    gguf = tmp_path / "model-finetune-q4_k_m.gguf"
    (tmp_path / "decoy.gguf").touch()
    if failure == "load":
        gguf.touch()
    monkeypatch.setattr(config, "GGUF_MODEL_PATH", str(gguf))
    monkeypatch.setattr(config, "MODEL_AUTO_DOWNLOAD", False)
    monkeypatch.delenv("GGUF_MODEL_PATH", raising=False)
    monkeypatch.setattr(model_loader, "_preload_cuda_libs", lambda: None)
    monkeypatch.setattr(model_loader, "state", model_loader.ModelState())
    model_loader.state.engine = "llama_cpp"

    def fail(**kwargs):
        raise ValueError("synthetic failure")

    if failure == "download":
        monkeypatch.setattr(model_loader, "ensure_gguf", lambda path: fail())
    monkeypatch.setitem(sys.modules, "llama_cpp", SimpleNamespace(Llama=fail))
    with pytest.raises(RuntimeError, match="GGUF"):
        model_loader.load_model()
    assert model_loader.state.engine is None
    assert model_loader.state.llm is None


def make_env_project(tmp_path):
    project = tmp_path / "project"
    core = project / "app" / "core"
    services = project / "app" / "services"
    core.mkdir(parents=True)
    services.mkdir(parents=True)
    for module, target in ((config, core), (service_logging, core),
                           (model_loader, services), (model_fetch, services)):
        shutil.copy(module.__file__, target)
    (project / ".env").write_text(
        "MODEL_ENGINE=invalid\nPROMPT_VERSION=invalid\nLORA_PATH=/missing\n"
        "CV_MODEL_VERSION=invalid\nMAX_NEW_TOKENS=1200\nMODEL_AUTO_DOWNLOAD=0\n"
        "GGUF_MODEL_PATH=./merged_model/model-finetune-q4_k_m.gguf\n")
    return project


def run_isolated(project, cwd, code, **overrides):
    env = os.environ.copy()
    for key in ("GGUF_MODEL_PATH", "MAX_NEW_TOKENS", "MODEL_AUTO_DOWNLOAD",
                "PYTHON_DOTENV_DISABLED", "PROMPT_LOOKUP_TOKENS", "LLAMA_FLASH_ATTN"):
        env.pop(key, None)
    env.update(overrides, PYTHONPATH=str(project))
    return subprocess.run([sys.executable, "-c", code], cwd=cwd, env=env,
                          capture_output=True, text=True)


@pytest.mark.parametrize("override", [False, True])
def test_env_file_anchored_to_service_and_os_precedence(tmp_path, override):
    project = make_env_project(tmp_path)
    code = ("import json; from app.core import config as c; "
            "print(json.dumps([c.GGUF_MODEL_PATH, c.MAX_NEW_TOKENS]))")
    overrides = {"MAX_NEW_TOKENS": "321", "GGUF_MODEL_PATH": "custom.gguf"} if override else {}
    result = run_isolated(project, tmp_path, code, **overrides)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == (
        ["custom.gguf", 321] if override
        else ["./merged_model/model-finetune-q4_k_m.gguf", 1200])


def test_startup_from_env_uses_exact_gguf_with_stub(tmp_path):
    project = make_env_project(tmp_path)
    gguf = project / "merged_model" / "model-finetune-q4_k_m.gguf"
    gguf.parent.mkdir()
    gguf.touch()
    (tmp_path / "llama_cpp.py").write_text(
        "class Llama:\n"
        "    def __init__(self, **kwargs):\n"
        "        assert kwargs['model_path'].endswith('/model-finetune-q4_k_m.gguf')\n")
    code = ("from app.services import model_loader as m; m.load_model(); "
            "assert m.state.engine == 'llama_cpp'; print(m.state.gguf_path_used)")
    result = run_isolated(project, tmp_path, code)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith(str(gguf))


def test_api_startup_health_and_extraction_with_llama_stub(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app import main
    from tests.conftest import FakeLlm

    gguf = tmp_path / "model-finetune-q4_k_m.gguf"
    gguf.touch()
    monkeypatch.setattr(config, "GGUF_MODEL_PATH", str(gguf))
    monkeypatch.setattr(config, "KG_ENABLED", False)
    monkeypatch.setattr(config, "LLAMA_FLASH_ATTN", False)
    monkeypatch.setattr(config, "PROMPT_LOOKUP_TOKENS", 0)
    monkeypatch.setattr(model_loader, "state", model_loader.ModelState())
    # routes and generator imported the original state; keep them on the same stub state.
    monkeypatch.setattr("app.api.routes.state", model_loader.state)
    monkeypatch.setattr("app.services.generator.state", model_loader.state)
    monkeypatch.setattr(model_loader, "_preload_cuda_libs", lambda: None)
    monkeypatch.setattr(main, "load_model", model_loader.load_model)
    monkeypatch.setitem(sys.modules, "llama_cpp", SimpleNamespace(Llama=lambda **kw: FakeLlm()))
    for key in ("MODEL_ENGINE", "PROMPT_VERSION", "CV_MODEL_VERSION", "LORA_PATH"):
        monkeypatch.setenv(key, "invalid")
    with TestClient(main.app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["model"] == str(gguf)
        assert health.json()["engine"] == "llama_cpp"
        assert "prompt_version" not in health.json()
        response = client.post("/api/v1/extract-cv", json={"cv_text": "Synthetic Name"})
        assert response.status_code == 200
        assert response.json()["data"]["personal_info"]["full_name"] == "Synthetic Name"
