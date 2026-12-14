"""Offline GGUF download checks; credentials exist only in memory."""

import hashlib
from io import BytesIO
import secrets
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

import pytest

from app.core import config
from app.services import model_fetch, model_loader


PAYLOAD = b"GGUF synthetic model"


@pytest.fixture(autouse=True)
def isolated_download_config(monkeypatch):
    monkeypatch.setattr(config, "MODEL_AUTO_DOWNLOAD", True)
    monkeypatch.setattr(config, "HF_READ_TOKEN", "")
    monkeypatch.setattr(config, "HF_MODEL_REPO", "synthetic/models")
    monkeypatch.setattr(config, "HF_BASE_URL", "http://localhost:12345")
    monkeypatch.setattr(config, "GGUF_SHA256", hashlib.sha256(PAYLOAD).hexdigest())
    monkeypatch.setattr(model_fetch.time, "sleep", lambda _: None)

    def no_network(*args, **kwargs):
        pytest.fail("Unexpected network access")

    monkeypatch.setattr(model_fetch, "urlopen", no_network)


def response(payload=PAYLOAD):
    stream = BytesIO(payload)
    stream.headers = {"Content-Length": str(len(payload))}
    return stream


def test_existing_file_never_downloaded_or_hashed(monkeypatch, tmp_path):
    target = tmp_path / "existing.gguf"
    target.write_bytes(PAYLOAD)

    def no_hash(*args, **kwargs):
        pytest.fail("Existing GGUF must not be hashed")

    monkeypatch.setattr(model_fetch.hashlib, "sha256", no_hash)
    model_fetch.ensure_gguf(target)
    assert target.read_bytes() == PAYLOAD


def test_download_success(monkeypatch, tmp_path, caplog):
    target = tmp_path / "new-directory" / "model-finetune-q4_k_m.gguf"
    calls = []
    monkeypatch.setattr(config, "GGUF_SHA256", None)
    monkeypatch.setitem(model_fetch.KNOWN_SHA256, target.name, hashlib.sha256(PAYLOAD).hexdigest())

    def open_response(request, timeout):
        calls.append((request.full_url, timeout))
        return response()

    monkeypatch.setattr(model_fetch, "urlopen", open_response)
    with caplog.at_level("INFO", logger="AI-Service"):
        model_fetch.ensure_gguf(target)
    assert target.read_bytes() == PAYLOAD
    assert not target.with_suffix(".gguf.part").exists()
    assert calls == [(
        "http://localhost:12345/synthetic/models/resolve/main/model-finetune-q4_k_m.gguf",
        model_fetch.DOWNLOAD_TIMEOUT,
    )]
    assert "100%" in caplog.text


def test_checksum_mismatch_removes_partial(monkeypatch, tmp_path):
    target = tmp_path / "model.gguf"
    monkeypatch.setattr(config, "GGUF_SHA256", "0" * 64)
    monkeypatch.setattr(model_fetch, "urlopen", lambda *a, **kw: response())
    with pytest.raises(RuntimeError, match="SHA256"):
        model_fetch.ensure_gguf(target)
    assert not target.exists()
    assert not (tmp_path / "model.gguf.part").exists()


def test_unknown_filename_refused_without_network(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "GGUF_SHA256", None)
    with pytest.raises(RuntimeError, match="SHA256"):
        model_fetch.ensure_gguf(tmp_path / "unknown.gguf")


@pytest.mark.parametrize("status", [401, 403, 404])
@pytest.mark.parametrize("authenticated", [False, True])
def test_auth_error_is_actionable_and_sanitized(monkeypatch, tmp_path, caplog, status, authenticated):
    # Random synthetic value, never saved, printed or included in assert diffs.
    credential = secrets.token_urlsafe()
    if authenticated:
        monkeypatch.setattr(config, "HF_READ_TOKEN", credential)

    def denied(request, timeout):
        raise HTTPError(request.full_url, status, "Denied", {}, None)

    monkeypatch.setattr(model_fetch, "urlopen", denied)
    with pytest.raises(RuntimeError, match="HF_READ_TOKEN") as caught:
        model_fetch.ensure_gguf(tmp_path / "model.gguf")
    sanitized = credential not in str(caught.value) and credential not in caplog.text
    assert sanitized
    assert not (tmp_path / "model.gguf").exists()
    assert not (tmp_path / "model.gguf.part").exists()


def test_auto_download_disabled(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MODEL_AUTO_DOWNLOAD", False)
    model_fetch.ensure_gguf(tmp_path / "model.gguf")
    assert not (tmp_path / "model.gguf").exists()


def test_authorization_header_sent(monkeypatch, tmp_path):
    credential = secrets.token_urlsafe()
    monkeypatch.setattr(config, "HF_READ_TOKEN", credential)
    verified = []

    def open_response(request, timeout):
        verified.append(request.get_header("Authorization") == f"Bearer {credential}")
        return response()

    monkeypatch.setattr(model_fetch, "urlopen", open_response)
    model_fetch.ensure_gguf(tmp_path / "model.gguf")
    assert verified == [True]


def test_invalid_header_error_does_not_expose_credential(monkeypatch, tmp_path, caplog):
    credential = secrets.token_urlsafe()
    monkeypatch.setattr(config, "HF_READ_TOKEN", credential)

    def invalid_header(*args, **kwargs):
        raise ValueError(credential)

    monkeypatch.setattr(model_fetch, "urlopen", invalid_header)
    with pytest.raises(RuntimeError) as caught:
        model_fetch.ensure_gguf(tmp_path / "model.gguf")
    sanitized = credential not in str(caught.value) and credential not in caplog.text
    assert sanitized
    assert caught.value.__suppress_context__


@pytest.mark.parametrize("enabled", ["0", "false", "no", "off"])
def test_auto_download_env_disabled(enabled):
    env = os.environ.copy()
    env["MODEL_AUTO_DOWNLOAD"] = enabled
    env["PYTHON_DOTENV_DISABLED"] = "1"
    result = subprocess.run(
        [sys.executable, "-c", "from app.core.config import MODEL_AUTO_DOWNLOAD; print(MODEL_AUTO_DOWNLOAD)"],
        cwd=Path(__file__).resolve().parents[1],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "False"


@pytest.mark.parametrize("failure", ["network", "http", "truncated"])
def test_transient_failure_retried_then_succeeds(monkeypatch, tmp_path, failure):
    calls = []

    def open_response(request, timeout):
        calls.append(1)
        if len(calls) == 1:
            if failure == "http":
                raise HTTPError(request.full_url, 503, "Unavailable", {}, None)
            if failure == "network":
                raise URLError("Temporary failure")
            stream = response(PAYLOAD[:4])
            stream.headers["Content-Length"] = str(len(PAYLOAD))
            return stream
        return response()

    monkeypatch.setattr(model_fetch, "urlopen", open_response)
    target = tmp_path / "model.gguf"
    model_fetch.ensure_gguf(target)
    assert len(calls) == 2
    assert target.read_bytes() == PAYLOAD
    assert not (tmp_path / "model.gguf.part").exists()


def test_retries_are_bounded_and_clean_partial(monkeypatch, tmp_path):
    calls = []

    def interrupted(request, timeout):
        calls.append(1)
        stream = response()

        def broken_read(size):
            if stream.tell():
                raise ConnectionResetError()
            return BytesIO.read(stream, 4)

        stream.read = broken_read
        return stream

    monkeypatch.setattr(model_fetch, "urlopen", interrupted)
    with pytest.raises(RuntimeError, match="3"):
        model_fetch.ensure_gguf(tmp_path / "model.gguf")
    assert len(calls) == 3
    assert not (tmp_path / "model.gguf").exists()
    assert not (tmp_path / "model.gguf.part").exists()


def test_loader_fetches_configured_path_before_loading(monkeypatch, tmp_path):
    target = tmp_path / "model-finetune-q4_k_m.gguf"
    events = []
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(config, "GGUF_MODEL_PATH", target.name)
    monkeypatch.setenv("GGUF_MODEL_PATH", target.name)
    monkeypatch.setattr(config, "LLAMA_FLASH_ATTN", False)
    monkeypatch.setattr(config, "PROMPT_LOOKUP_TOKENS", 0)
    monkeypatch.setattr(model_loader, "state", model_loader.ModelState())
    monkeypatch.setattr(model_loader, "_preload_cuda_libs", lambda: None)

    def ensure(path):
        assert path == str(target)
        events.append("fetch")
        target.write_bytes(PAYLOAD)

    def llama(**kwargs):
        assert target.is_file()
        assert kwargs["model_path"] == str(target)
        events.append("load")
        return object()

    monkeypatch.setattr(model_loader, "ensure_gguf", ensure)
    monkeypatch.setitem(sys.modules, "llama_cpp", SimpleNamespace(Llama=llama))
    model_loader._load_llama_cpp()
    assert events == ["fetch", "load"]


def test_loader_fetch_error_never_selects_other_file(monkeypatch, tmp_path):
    (tmp_path / "other.gguf").write_bytes(PAYLOAD)
    monkeypatch.setattr(config, "GGUF_MODEL_PATH", str(tmp_path / "missing.gguf"))

    def fail(path):
        raise RuntimeError("SHA256 mismatch")

    monkeypatch.setattr(model_loader, "ensure_gguf", fail)
    with pytest.raises(RuntimeError, match="SHA256 mismatch"):
        model_loader._load_llama_cpp()


def test_only_v9_finetune_and_base_checksums_are_pinned():
    assert model_fetch.KNOWN_SHA256 == {
        "model-base-q4_k_m.gguf": "9819664322b0979f9fbea3a70873cf4ae09769c2b483280c772b5a7b275b5234",
        "model-finetune-q4_k_m.gguf": "ab3cea6aaabdcf78cd2f9d3dec02f394de31881a88d872c073360a3ae825afb2",
        "model-v9-q4_k_m.gguf": "c6d411119f061e6878c9b380f0d0e8d1c6b4a543fe91af28056886f2a494b980",
    }
