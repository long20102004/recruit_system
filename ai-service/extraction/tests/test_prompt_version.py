"""Single serving prompt and legacy environment compatibility, without real weights."""

import json
import os
import subprocess
import sys

import pytest

from app.services import generator, prompt


@pytest.mark.parametrize("version", ["v4", "v7", "v8", "invalid", ""])
def test_obsolete_environment_ignored(version):
    env = os.environ.copy()
    for name in ("GGUF_MODEL_PATH", "MAX_NEW_TOKENS"):
        env.pop(name, None)
    env.update(PROMPT_VERSION=version, MODEL_ENGINE="invalid", CV_MODEL_VERSION=version,
               LORA_PATH="/nonexistent/adapter", PYTHON_DOTENV_DISABLED="1")
    code = (
        "import json; from app.core import config as c; import main; "
        "print(json.dumps([c.GGUF_MODEL_PATH, c.MAX_NEW_TOKENS, "
        "[hasattr(c, k) for k in ('PROMPT_VERSION', 'MODEL_ENGINE', 'LORA_PATH', "
        "'DEFAULT_GGUF', 'DEFAULT_LORA', 'BASE_MODEL_NAME')]]))"
    )
    result = subprocess.run([sys.executable, "-c", code], env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [
        "./merged_model/model-finetune-q4_k_m.gguf", 4096, [False] * 6,
    ]


def test_single_prompt():
    assert generator.build_prompt("Synthetic CV") == prompt.render_prompt("Synthetic CV")


def test_serving_prompt_budget_and_health(monkeypatch, fake_engine, client):
    monkeypatch.setattr("app.core.config.MAX_NEW_TOKENS", 321)
    captured = {}

    def generate(self, **kwargs):
        captured.update(kwargs)
        return {"choices": [{"text": '{"personal_info":{"full_name":"Synthetic Name"}}'}]}

    monkeypatch.setattr(type(fake_engine), "__call__", generate)
    assert client.post("/api/v1/extract-cv", json={"cv_text": "Synthetic CV"}).status_code == 200
    assert captured["prompt"] == prompt.render_prompt("Synthetic CV")
    assert captured["max_tokens"] == 321
    health = client.get("/health").json()
    assert health["engine"] == "llama_cpp"
    assert health["model"] == "/models/fake.gguf"
    assert not {"prompt_version", "lora", "device"} & health.keys()
